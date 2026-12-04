# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest
from requests import Response

from digitalhub.stores.client.client import Client
from digitalhub.utils.exceptions import UnauthorizedError

READ_PROJECT = "/api/v1/projects/demo"


def _response(status_code: int, body: str) -> Response:
    response = Response()
    response.status_code = status_code
    response.url = "https://core.example/api/v1/projects/demo"
    response.headers = {}
    response._content = body.encode()
    return response


def _auth(token: str) -> Mock:
    auth = Mock(name=token)
    auth.get_endpoint.return_value = "https://core.example"
    auth.authenticate.return_value = {"Authorization": f"Bearer {token}"}
    auth.invalidate.return_value = True
    return auth


def _sent_tokens(transport: Mock) -> list[str]:
    return [call.kwargs["headers"]["Authorization"] for call in transport.send.call_args_list]


def test_clients_with_different_credentials_share_one_transport() -> None:
    transport = Mock()
    transport.send.side_effect = lambda *args, **kwargs: _response(200, '{"name": "demo"}')
    first = Client(transport, _auth("first"))
    second = Client(transport, _auth("second"))

    first.get(READ_PROJECT)
    second.get(READ_PROJECT)

    assert _sent_tokens(transport) == ["Bearer first", "Bearer second"]


def test_unauthorized_response_invalidates_only_the_client_that_received_it() -> None:
    first_auth = _auth("first")
    second_auth = _auth("second")
    transport = Mock()
    transport.send.side_effect = [
        _response(401, "Unauthorized"),
        _response(401, "Unauthorized"),
        _response(200, '{"name": "demo"}'),
    ]
    first = Client(transport, first_auth)
    second = Client(transport, second_auth)

    with pytest.raises(UnauthorizedError):
        first.get(READ_PROJECT)
    second.get(READ_PROJECT)

    first_auth.invalidate.assert_called_once()
    second_auth.invalidate.assert_not_called()
    assert transport.send.call_count == 3
