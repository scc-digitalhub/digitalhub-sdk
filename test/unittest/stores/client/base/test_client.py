# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import json
from unittest.mock import Mock, call

import pytest
from requests import Response

from digitalhub.stores.client.client import Client
from digitalhub.stores.client.common.constants import K8S_RESOURCE_PROFILES_KEY, WELL_KNOWN_CONFIGURATION
from digitalhub.stores.client.paths import PAGE_START
from digitalhub.utils.exceptions import BackendError, ClientError, ForbiddenError, UnauthorizedError

ENDPOINT = "https://core.test"
BEARER = {"Authorization": "Bearer A0"}
JSON = {"Content-Type": "application/json"}


def _response(status_code: int = 200, body: object = None, headers: dict | None = None) -> Response:
    response = Response()
    response.status_code = status_code
    response.headers.update(headers or {})
    response._content = b"" if body is None else json.dumps(body).encode()
    return response


@pytest.fixture
def identity() -> Mock:
    identity = Mock()
    identity.get_endpoint.return_value = ENDPOINT
    identity.authenticate.return_value = BEARER
    return identity


@pytest.fixture
def transport() -> Mock:
    transport = Mock()
    transport.send.return_value = _response(body={})
    return transport


@pytest.fixture
def client(transport, identity) -> Client:
    return Client(transport, identity)


def test_get_and_delete_send_the_path_and_params(client, transport) -> None:
    transport.send.return_value = _response(body={"name": "demo"})

    assert client.get("/api/v1/projects/demo") == {"name": "demo"}
    client.delete("/api/v1/-/demo/artifacts", params={"cascade": "true", "name": "artifact"})

    assert transport.send.call_args_list == [
        call("GET", f"{ENDPOINT}/api/v1/projects/demo", headers=BEARER, params=None),
        call(
            "DELETE",
            f"{ENDPOINT}/api/v1/-/demo/artifacts",
            headers=BEARER,
            params={"cascade": "true", "name": "artifact"},
        ),
    ]


def test_post_put_and_patch_send_the_payload_as_json(client, transport) -> None:
    client.post("/api/v1/-/demo/runs/r1/stop", payload={}, params={"reason": "why"})
    client.put("/api/v1/-/demo/models/m1/metrics/acc", payload=[1, 2])
    client.patch("/api/v1/-/demo/artifacts/a1", payload={"status": {}}, params={"force": "true"})

    assert transport.send.call_args_list == [
        call(
            "POST",
            f"{ENDPOINT}/api/v1/-/demo/runs/r1/stop",
            headers={**JSON, **BEARER},
            params={"reason": "why"},
            data="{}",
        ),
        call(
            "PUT",
            f"{ENDPOINT}/api/v1/-/demo/models/m1/metrics/acc",
            headers={**JSON, **BEARER},
            params=None,
            data="[1, 2]",
        ),
        call(
            "PATCH",
            f"{ENDPOINT}/api/v1/-/demo/artifacts/a1",
            headers={**JSON, **BEARER},
            params={"force": "true"},
            data='{"status": {}}',
        ),
    ]


def test_an_empty_body_is_an_empty_dict(client, transport) -> None:
    transport.send.return_value = _response(body=None)

    assert client.delete("/api/v1/-/demo/artifacts/a1") == {}


def test_options_returns_the_allowed_methods(client, transport) -> None:
    transport.send.return_value = _response(headers={"Allow": "GET, PUT,PATCH ,DELETE,OPTIONS"})

    assert client.options("/api/v1/-/demo/artifacts/a1") == ["GET", "PUT", "PATCH", "DELETE", "OPTIONS"]
    transport.send.assert_called_once_with("OPTIONS", f"{ENDPOINT}/api/v1/-/demo/artifacts/a1", headers=BEARER)


def test_options_raises_for_an_error_response(client, transport) -> None:
    transport.send.return_value = _response(404, "not found")

    with pytest.raises(BackendError):
        client.options("/api/v1/-/demo/artifacts/a1")


def test_first_stops_after_the_first_non_empty_page(client, transport) -> None:
    transport.send.return_value = _response(body={"content": [{"id": "first"}, {"id": "second"}], "totalPages": 3})

    assert client.first("/api/v1/-/demo/artifacts", params={"name": "a"}) == {"id": "first"}
    assert [c.kwargs["params"] for c in transport.send.call_args_list] == [{"name": "a", "page": PAGE_START}]


def test_first_raises_for_empty_pages(client, transport) -> None:
    transport.send.return_value = _response(body={"content": [], "totalPages": 1})

    with pytest.raises(BackendError, match="No object found"):
        client.first("/api/v1/-/demo/artifacts")


def test_list_collects_every_page(client, transport) -> None:
    transport.send.side_effect = [
        _response(body={"content": [{"id": "first"}], "totalPages": 2}),
        _response(body={"content": [{"id": "second"}], "totalPages": 2}),
    ]

    assert client.list("/api/v1/-/demo/artifacts") == [{"id": "first"}, {"id": "second"}]
    assert [c.kwargs["params"] for c in transport.send.call_args_list] == [{"page": 0}, {"page": 1}]


def test_list_starts_from_the_page_in_the_params(client, transport) -> None:
    transport.send.return_value = _response(body={"content": [], "totalPages": 1})
    params = {"q": "x", "page": 0, "size": 25, "sort": "created,DESC"}

    client.list("/api/v1/-/demo/solr/search/item", params=params)

    assert transport.send.call_args.kwargs["params"] == params


def test_get_k8s_resource_profiles_reads_the_well_known_configuration(client, transport) -> None:
    transport.send.return_value = _response(body={K8S_RESOURCE_PROFILES_KEY: ["gpu", "cpu"]})

    assert client.get_k8s_resource_profiles() == ["gpu", "cpu"]
    assert transport.send.call_args.args == ("GET", ENDPOINT + WELL_KNOWN_CONFIGURATION)


def test_an_unsupported_api_level_raises(client, transport) -> None:
    transport.send.return_value = _response(body={}, headers={"X-Api-Level": "1"})

    with pytest.raises(ClientError, match="API level not supported"):
        client.get("/api/v1/projects/demo")


def test_a_rejected_request_is_sent_again_with_the_refreshed_credentials(client, transport, identity) -> None:
    identity.authenticate.side_effect = [BEARER, {"Authorization": "Basic dTpw"}]
    identity.invalidate.return_value = True
    transport.send.side_effect = [_response(401, "Unauthorized"), _response(body={"result": "ok"})]

    assert client.post("/api/v1/projects", payload={}) == {"result": "ok"}

    identity.invalidate.assert_called_once_with(BEARER, False)
    assert transport.send.call_args_list[1] == call(
        "POST",
        f"{ENDPOINT}/api/v1/projects",
        attempt=2,
        headers={**JSON, "Authorization": "Basic dTpw"},
        params=None,
        data="{}",
    )


def test_a_request_rejected_twice_raises_unauthorized(client, transport, identity) -> None:
    identity.invalidate.return_value = True
    transport.send.return_value = _response(401, "Unauthorized")

    with pytest.raises(UnauthorizedError):
        client.get("/api/v1/projects/demo")

    assert transport.send.call_count == 2
    identity.invalidate.assert_called_once()


def test_a_rejected_request_is_not_sent_again_without_working_credentials(client, transport, identity) -> None:
    identity.invalidate.return_value = False
    transport.send.return_value = _response(401, "Unauthorized")

    with pytest.raises(UnauthorizedError):
        client.get("/api/v1/projects/demo")

    assert transport.send.call_count == 1


def test_a_forbidden_request_does_not_refresh_the_credentials(client, transport, identity) -> None:
    transport.send.return_value = _response(403, "Forbidden")

    with pytest.raises(ForbiddenError):
        client.get("/api/v1/projects/demo")

    identity.invalidate.assert_not_called()
    assert transport.send.call_count == 1
