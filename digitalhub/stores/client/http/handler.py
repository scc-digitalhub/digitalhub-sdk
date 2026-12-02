# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import replace
from typing import Any

from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.utils import with_default_timeout
from digitalhub.stores.client.http.response import ResponseProcessor
from digitalhub.utils.exceptions import UnauthorizedError
from digitalhub.utils.uri_utils import has_remote_scheme

if typing.TYPE_CHECKING:
    from requests import Response

    from digitalhub.stores.client.auth.provider import AuthProvider
    from digitalhub.stores.client.http.request import BackendReq
    from digitalhub.stores.client.http.transport import HttpTransport


class HttpRequestHandler:
    """
    Send requests to DHCore through the transport, with authentication and response processing.

    On a 401 it refreshes the credentials and retries the request once.
    """

    def __init__(
        self,
        auth: AuthProvider,
        transport: HttpTransport,
        config: ClientConfig | None = None,
    ) -> None:
        self._auth = auth
        self._transport = transport
        self._config = config if config is not None else ClientConfig()
        self._response_processor = ResponseProcessor()

    def execute_request(self, backend_request: BackendReq) -> Any:
        """Send a request and return its parsed body; a 401 refreshes the credentials and retries once."""
        backend_request = self._prepare(backend_request)
        response = self._transport.execute(backend_request)
        try:
            return self._response_processor.process(response)
        except UnauthorizedError:
            if not self._auth.invalidate(backend_request):
                raise
            response = self._transport.execute(
                self._auth.authenticate(backend_request),
                attempt=2,
                retry_reason="unauthorized",
            )
            return self._response_processor.process(response)

    def send(self, backend_request: BackendReq) -> Response:
        """
        Send a request and return the response without processing it.

        Like the other requests, a 401 refreshes the credentials and the
        request is retried once.
        """
        backend_request = self._prepare(backend_request)
        response = self._transport.execute(backend_request)
        if response.status_code == 401 and self._auth.invalidate(backend_request):
            response = self._transport.execute(
                self._auth.authenticate(backend_request),
                attempt=2,
                retry_reason="unauthorized",
            )
        return response

    def _prepare(self, backend_request: BackendReq) -> BackendReq:
        """Authenticate the request, prefix the endpoint to its path and set the default timeout."""
        if backend_request.authenticate:
            backend_request = self._auth.authenticate(backend_request)
        api = backend_request.api
        api = api if has_remote_scheme(api) else f"{self._auth.get_endpoint()}{api}"
        return with_default_timeout(replace(backend_request, api=api), self._config.http_timeout)
