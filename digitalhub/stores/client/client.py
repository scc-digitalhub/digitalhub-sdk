# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import Any

from digitalhub.stores.client.auth.client_configurator import ClientConfigurator
from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.constants import (
    K8S_RESOURCE_PROFILES_KEY,
    PROXY_HOST_HEADER,
    WELL_KNOWN_CONFIGURATION,
)
from digitalhub.stores.client.common.enums import ConfigurationVars, OpsType
from digitalhub.stores.client.executor.executor import ClientOpExecutor
from digitalhub.stores.client.http.handler import HttpRequestHandler
from digitalhub.stores.client.http.request import BackendReq
from digitalhub.utils.exceptions import ClientError

if typing.TYPE_CHECKING:
    from requests import Response

    from digitalhub.stores.client.auth.provider import AuthProvider
    from digitalhub.stores.client.compiler.operation import ClientOp
    from digitalhub.stores.client.http.transport import HttpTransport


class Client:
    """
    Client of the DigitalHub Core API.

    It handles API versions, pagination, token refresh and error parsing. A client is cheap to
    build and holds no global state: the transport is shared and owned by whoever builds the
    client, and is not closed by it; the auth provider decides whose credentials the requests
    carry; ``config`` defaults to ``ClientConfig()``, not to the global configuration.
    """

    def __init__(
        self,
        transport: HttpTransport,
        auth: AuthProvider,
        config: ClientConfig | None = None,
    ) -> None:
        """Initialize the client and its internal components."""
        self._config = config if config is not None else ClientConfig()
        self._auth = auth
        self._http_handler = HttpRequestHandler(auth, transport, self._config)
        self._executor = ClientOpExecutor(self._http_handler, self._config)

    ##############################
    # CRUD methods
    ##############################

    def execute(self, request: ClientOp) -> Any:
        """Compile and execute one semantic backend operation request."""
        return self._executor.execute(request)

    def execute_list(self, request: ClientOp) -> list[dict[str, Any]]:
        """Compile and execute a paginated semantic list request."""
        return self._executor.execute_list(request)

    def execute_first(self, request: ClientOp) -> dict[str, Any]:
        """Compile and execute a list request, returning its first object."""
        return self._executor.execute_first(request)

    def proxy_request(self, host: str, method: str, path: str, **kwargs) -> Response:
        """
        Send a request to a cluster service through the proxy in front of Core.

        The request goes to ``path`` on the proxy configured with ``DHCORE_PROXY``, with the
        client's credentials and the service (``host:port``) in the ``X-Proxy-Host`` header.
        ``kwargs`` go to ``requests.request()``, and the response is returned without processing.
        Raise ClientError if no proxy is configured.
        """
        proxy = self._auth.get_proxy()
        if proxy is None:
            raise ClientError(
                f"Service {host} cannot be reached from here and no proxy is configured: "
                f"set {ConfigurationVars.DHCORE_PROXY.value}."
            )
        headers = {**(kwargs.pop("headers", None) or {}), PROXY_HOST_HEADER: host}
        return self._http_handler.send(BackendReq.from_http(method, f"{proxy}{path}", headers=headers, **kwargs))

    def get_k8s_resource_profiles(self) -> list[str]:
        """
        Get the Kubernetes resource profile names that Core publishes in its well-known configuration.
        """
        data = self._http_handler.execute_request(
            BackendReq("GET", WELL_KNOWN_CONFIGURATION, operation=OpsType.CONFIG_K8S_RESOURCE_PROFILES)
        )
        return data.get(K8S_RESOURCE_PROFILES_KEY, [])

    ##############################
    # Facade methods
    ##############################

    def _identity(self) -> ClientConfigurator:
        """Return the user identity behind this client, for credential and profile operations."""
        if isinstance(self._auth, ClientConfigurator):
            return self._auth
        raise ClientError("Credentials and profiles are available only on a client of the user identity.")

    def eval_retry(self, check_token_validity: bool = False) -> bool:
        """
        Refresh the user's credentials; True if they were refreshed or a valid environment token was found.
        """
        return self._identity().evaluate_refresh(check_token_validity=check_token_validity)

    def get_credentials_and_config(self) -> dict:
        """
        Get current authentication credentials and configuration.
        """
        return self._identity().get_credentials_and_config()

    def set_current_profile(self, profile: str) -> None:
        """
        Set the current credentials profile.
        """
        self._identity().set_current_profile(profile)

    def get_current_profile(self) -> str:
        """
        Get the name of the current credentials profile.
        """
        return self._identity().get_current_profile()
