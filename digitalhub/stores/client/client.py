# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import builtins
import typing
from collections.abc import Iterator
from typing import Any
from warnings import warn

from digitalhub.stores.client.common.constants import (
    K8S_RESOURCE_PROFILES_KEY,
    LIB_API_LEVEL,
    MAX_API_LEVEL,
    MIN_API_LEVEL,
    PROXY_HOST_HEADER,
    WELL_KNOWN_CONFIGURATION,
)
from digitalhub.stores.client.common.enums import ConfigurationVars
from digitalhub.stores.client.http import parse_response_json, raise_for_response_error
from digitalhub.stores.client.paths import PAGE_START
from digitalhub.utils.exceptions import BackendError, ClientError
from digitalhub.utils.generic_utils import dump_json

if typing.TYPE_CHECKING:
    from requests import Response

    from digitalhub.stores.client.http import HttpTransport
    from digitalhub.stores.client.identity import Identity


class Client:
    """
    Client of the DigitalHub Core API.

    It handles API versions, pagination, token refresh and error parsing. A client is cheap to
    build and holds no global state: the transport is shared and owned by whoever builds the
    client, and is not closed by it; the identity decides whose credentials the requests carry.
    """

    def __init__(self, transport: HttpTransport, identity: Identity) -> None:
        self._transport = transport
        self._identity = identity

    ##############################
    # CRUD methods
    ##############################

    def get(self, path: str, params: dict | None = None) -> Any:
        """GET ``path`` on Core and return the parsed body."""
        return self._send("GET", path, params)

    def post(self, path: str, payload: Any = None, params: dict | None = None) -> Any:
        """POST ``payload`` as JSON to ``path`` on Core and return the parsed body."""
        return self._send("POST", path, params, payload)

    def put(self, path: str, payload: Any = None, params: dict | None = None) -> Any:
        """PUT ``payload`` as JSON to ``path`` on Core and return the parsed body."""
        return self._send("PUT", path, params, payload)

    def patch(self, path: str, payload: Any = None, params: dict | None = None) -> Any:
        """PATCH ``payload`` as JSON to ``path`` on Core and return the parsed body."""
        return self._send("PATCH", path, params, payload)

    def delete(self, path: str, params: dict | None = None) -> Any:
        """DELETE ``path`` on Core and return the parsed body."""
        return self._send("DELETE", path, params)

    def options(self, path: str) -> builtins.list[str]:
        """OPTIONS ``path`` on Core and return the HTTP methods it allows, from the ``Allow`` header."""
        response = self._authorized("OPTIONS", self._identity.get_endpoint() + path)
        raise_for_response_error(response)
        return [method.strip() for method in response.headers.get("Allow", "").split(",") if method.strip()]

    def list(self, path: str, params: dict | None = None) -> builtins.list[dict]:
        """GET every page of a paginated ``path`` and return their objects."""
        return list(self._pages(path, params))

    def first(self, path: str, params: dict | None = None) -> dict:
        """GET the first object of a paginated ``path``, without reading the other pages."""
        for obj in self._pages(path, params):
            return obj
        raise BackendError("No object found.")

    def _send(self, method: str, path: str, params: dict | None, payload: Any = None) -> Any:
        """Send a request to ``path`` on Core, with an optional JSON payload, and return the parsed body."""
        url = self._identity.get_endpoint() + path
        if payload is None:
            response = self._authorized(method, url, params=params)
        else:
            headers = {"Content-Type": "application/json"}
            response = self._authorized(method, url, params=params, headers=headers, data=dump_json(payload))
        _check_api_level(response)
        raise_for_response_error(response)
        return parse_response_json(response)

    def _authorized(
        self, method: str, url: str, headers: dict | None = None, *, check_token_validity: bool = False, **kwargs: Any
    ) -> Response:
        """
        Send a request with the credentials; after a 401 they are refreshed and the request is sent once more.

        With ``check_token_validity``, it is sent again only if Core no longer accepts the credentials.
        """
        headers = headers or {}
        credentials = self._identity.authenticate()
        response = self._transport.send(method, url, headers={**headers, **credentials}, **kwargs)
        if response.status_code != 401 or not self._identity.invalidate(credentials, check_token_validity):
            return response
        credentials = self._identity.authenticate()
        return self._transport.send(method, url, attempt=2, headers={**headers, **credentials}, **kwargs)

    def _pages(self, path: str, params: dict | None) -> Iterator[dict]:
        """Yield the objects of a paginated ``path``, one page at a time."""
        params = {**(params or {})}
        params.setdefault("page", PAGE_START)
        while True:
            response = self.get(path, params)
            yield from response["content"]
            if not response["content"] or params["page"] >= (response["totalPages"] - 1):
                return
            params = {**params, "page": params["page"] + 1}

    def proxy_request(self, host: str, method: str, path: str, **kwargs) -> Response:
        """
        Send a request to a cluster service through the proxy in front of Core.

        The request goes to ``path`` on the proxy configured with ``DHCORE_PROXY``, with the
        client's credentials and the service (``host:port``) in the ``X-Proxy-Host`` header.
        ``kwargs`` go to ``requests.request()``, and the response is returned without processing.
        After a 401 the request is sent again only if Core no longer accepts the credentials:
        otherwise the 401 came from the service. Raise ClientError if no proxy is configured.
        """
        proxy = self._identity.get_proxy()
        if proxy is None:
            raise ClientError(
                f"Service {host} cannot be reached from here and no proxy is configured: "
                f"set {ConfigurationVars.DHCORE_PROXY.value}."
            )
        headers = {**(kwargs.pop("headers", None) or {}), PROXY_HOST_HEADER: host}
        return self._authorized(method, f"{proxy}{path}", headers=headers, check_token_validity=True, **kwargs)

    def get_k8s_resource_profiles(self) -> builtins.list[str]:
        """
        Get the Kubernetes resource profile names that Core publishes in its well-known configuration.
        """
        return self.get(WELL_KNOWN_CONFIGURATION).get(K8S_RESOURCE_PROFILES_KEY, [])


def _check_api_level(response: Response) -> None:
    """Raise if Core's API level is not supported, and warn if it is newer than the SDK's."""
    if "X-Api-Level" not in response.headers:
        return
    core_api_level = int(response.headers["X-Api-Level"])
    if not (MIN_API_LEVEL <= core_api_level <= MAX_API_LEVEL):
        raise ClientError("Backend API level not supported.")
    if LIB_API_LEVEL < core_api_level:
        warn("Backend API level is higher than library version. Consider updating the package.")
