# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest
from requests import Response

from digitalhub.stores.client.client import Client
from digitalhub.utils.exceptions import ClientError


class TokenIdentity:
    """Auth provider whose token changes when the backend rejects it, unless Core still accepts it."""

    def __init__(self, proxy: str | None = "https://proxy.test", core_accepts_token: bool = False) -> None:
        self.proxy = proxy
        self.core_accepts_token = core_accepts_token
        self.token = "expired"
        self.rejected: list[dict[str, str]] = []
        self.checks: list[bool] = []

    def get_endpoint(self) -> str:
        return "https://core.test"

    def get_proxy(self) -> str | None:
        return self.proxy

    def authenticate(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def invalidate(self, rejected: dict[str, str], check_token_validity: bool = False) -> bool:
        self.checks.append(check_token_validity)
        if check_token_validity and self.core_accepts_token:
            return False
        self.rejected.append(rejected)
        self.token = "refreshed"
        return True


def _response(status_code: int) -> Response:
    response = Response()
    response.status_code = status_code
    return response


def test_proxy_request_reaches_the_service_through_the_configured_proxy() -> None:
    transport = Mock()
    transport.send.return_value = _response(500)
    client = Client(transport, TokenIdentity())

    response = client.proxy_request(
        "model.ns:8080",
        "POST",
        "/v2/models/model/infer",
        json={"inputs": []},
        headers={"Accept": "application/json"},
    )

    # Returned as is: an error of the service is not an error of Core.
    assert response is transport.send.return_value
    transport.send.assert_called_once_with(
        "POST",
        "https://proxy.test/v2/models/model/infer",
        headers={"Accept": "application/json", "X-Proxy-Host": "model.ns:8080", "Authorization": "Bearer expired"},
        json={"inputs": []},
    )


def test_proxy_request_refreshes_the_credentials_once_when_rejected() -> None:
    identity = TokenIdentity()
    transport = Mock()
    transport.send.side_effect = [_response(401), _response(401)]
    client = Client(transport, identity)

    response = client.proxy_request("model.ns:8080", "GET", "/health")

    assert response.status_code == 401
    assert identity.checks == [True]
    assert identity.rejected == [{"Authorization": "Bearer expired"}]
    assert transport.send.call_count == 2
    assert transport.send.call_args.kwargs["headers"]["Authorization"] == "Bearer refreshed"


def test_proxy_request_returns_a_401_of_the_service_when_core_accepts_the_token() -> None:
    identity = TokenIdentity(core_accepts_token=True)
    transport = Mock()
    transport.send.return_value = _response(401)
    client = Client(transport, identity)

    response = client.proxy_request("model.ns:8080", "POST", "/v2/models/model/infer", json={"inputs": []})

    assert response is transport.send.return_value
    transport.send.assert_called_once()
    assert identity.rejected == []


def test_proxy_request_without_a_proxy_raises() -> None:
    transport = Mock()
    client = Client(transport, TokenIdentity(proxy=None))

    with pytest.raises(ClientError, match="set DHCORE_PROXY"):
        client.proxy_request("model.ns:8080", "GET", "/health")

    transport.send.assert_not_called()
