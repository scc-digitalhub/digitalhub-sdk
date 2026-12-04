# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import logging
import re
from unittest.mock import Mock

import pytest
from requests import PreparedRequest, Response
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import RequestException
from requests.exceptions import Timeout as RequestsTimeout

import digitalhub.stores.client.http as http_module
from digitalhub.stores.client.common.enums import OpsType
from digitalhub.stores.client.http import (
    REQUEST_TIMEOUT,
    HttpTransport,
    parse_response_json,
    raise_for_response_error,
)
from digitalhub.utils.exceptions import (
    BackendError,
    BadRequestError,
    EntityAlreadyExistsError,
    EntityNotExistsError,
    ForbiddenError,
    MissingSpecError,
    UnauthorizedError,
)

URL = "https://example.test/api/v1/-/demo/functions/abc-123"


def _response(status_code: int, body: str, url: str = URL) -> Response:
    response = Response()
    response.status_code = status_code
    response.url = url
    response.headers = {}
    response._content = body.encode()
    request = PreparedRequest()
    request.prepare(method="GET", url=url, headers={"Authorization": "Bearer token"}, data="payload")
    response.request = request
    return response


@pytest.fixture
def session_request(monkeypatch) -> Mock:
    """Replace ``requests.Session.request`` of the transports built afterwards."""
    request = Mock(return_value=_response(200, '{"result": "ok"}'))
    monkeypatch.setattr(http_module.requests.Session, "request", request)
    return request


def test_send_applies_the_default_timeout_unless_the_request_sets_one(session_request) -> None:
    transport = HttpTransport()

    transport.send("GET", URL)
    transport.send("GET", URL, timeout=None)
    transport.send("GET", URL, timeout=7)

    assert [call.kwargs["timeout"] for call in session_request.call_args_list] == [REQUEST_TIMEOUT, REQUEST_TIMEOUT, 7]


def test_send_passes_the_request_arguments_to_requests(session_request) -> None:
    response = HttpTransport().send(
        "POST", URL, OpsType.AUTH_REFRESH, params={"name": "demo"}, headers={"X-Test": "value"}, json={"a": 1}
    )

    assert response is session_request.return_value
    assert session_request.call_args.args == ("POST", URL)
    assert session_request.call_args.kwargs == {
        "params": {"name": "demo"},
        "headers": {"X-Test": "value"},
        "json": {"a": 1},
        "timeout": REQUEST_TIMEOUT,
    }


@pytest.mark.parametrize(
    ("transport_error", "expected_error", "message"),
    [
        (RequestsTimeout(), TimeoutError, "Request to DHCore backend timed out."),
        (RequestsConnectionError(), ConnectionError, "Unable to connect to DHCore backend."),
        (RequestException("broken transport"), BackendError, "Some error occurred. broken transport"),
    ],
)
def test_send_normalizes_transport_errors(session_request, transport_error, expected_error, message) -> None:
    session_request.side_effect = transport_error

    with pytest.raises(expected_error, match=message) as exc_info:
        HttpTransport().send("GET", URL)

    assert exc_info.value.__cause__ is transport_error


def test_send_logs_operation_attempt_and_redacted_details(session_request, monkeypatch, caplog) -> None:
    monkeypatch.setattr(http_module.logger, "propagate", True)
    monkeypatch.setattr(logging.getLogger("dhcore"), "propagate", True)

    with caplog.at_level(logging.DEBUG, logger=http_module.logger.name):
        HttpTransport().send("GET", URL, attempt=2, data="payload")

    assert "Operation: http.request" in caplog.text
    assert "Attempt: 2" in caplog.text
    assert URL in caplog.text
    assert "***REDACTED***" in caplog.text
    assert "payload" not in caplog.text
    assert "<body omitted>" in caplog.text
    assert '{"result":"ok"}' in caplog.text


def test_transport_configures_session_pools(monkeypatch) -> None:
    session = Mock()
    session_factory = Mock(return_value=session)
    adapter_factory = Mock(side_effect=[Mock(), Mock()])
    monkeypatch.setattr(http_module.requests, "Session", session_factory)
    monkeypatch.setattr(http_module, "HTTPAdapter", adapter_factory)

    HttpTransport()

    session_factory.assert_called_once_with()
    assert [call.kwargs for call in adapter_factory.call_args_list] == [
        {"pool_connections": 10, "pool_maxsize": 20},
        {"pool_connections": 10, "pool_maxsize": 20},
    ]
    assert [call.args[0] for call in session.mount.call_args_list] == ["http://", "https://"]


@pytest.mark.parametrize(
    ("status_code", "body", "expected_error"),
    [
        (400, "Refresh token does not exist", BadRequestError),
        (400, "missing spec", MissingSpecError),
        (400, "Duplicated entity", EntityAlreadyExistsError),
        (401, "Unauthorized", UnauthorizedError),
        (403, "Forbidden", ForbiddenError),
        # Core's NoSuchEntityException, as written since Core 0.16 and before.
        (404, '{"status":404,"message":"No such project."}', EntityNotExistsError),
        (404, "No such EntityName(value=project).", EntityNotExistsError),
        (404, "resource missing", BackendError),
        (500, "backend failure", BackendError),
    ],
)
def test_raise_for_response_error_maps_backend_status_and_body(
    status_code: int,
    body: str,
    expected_error: type[BackendError],
) -> None:
    with pytest.raises(expected_error, match=re.escape(body)):
        raise_for_response_error(_response(status_code, body))


def test_parse_response_json_normalizes_invalid_json() -> None:
    with pytest.raises(BackendError, match="could not be parsed"):
        parse_response_json(_response(200, "not-json"))


def test_parse_response_json_gives_an_empty_dict_for_an_empty_body() -> None:
    assert parse_response_json(_response(200, "")) == {}
