# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import threading

from digitalhub.stores.client.auth.auth_session import AuthSession
from digitalhub.stores.client.auth.config_manager import ConfigManager
from digitalhub.stores.client.auth.refresh import TokenRefreshService
from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.enums import AuthType
from digitalhub.stores.client.http.request import BackendReq
from digitalhub.stores.client.http.transport import HttpTransport


class ClientConfigurator:
    """
    DHCore client configurator: it coordinates credentials, authentication and token refresh.

    It picks the authentication method (personal access token exchange, OAuth2, access token or
    basic); after exchanging a personal access token it switches to the credentials file.
    It is the user's identity, implements ``AuthProvider``, and uses the transport only for
    auth requests, without owning it.
    """

    def __init__(self, transport: HttpTransport, config: ClientConfig | None = None) -> None:
        """
        Initialize DHCore configurator without performing network authentication.
        """
        config = config if config is not None else ClientConfig()
        self._config_manager = ConfigManager(config)
        self._auth_session = AuthSession(self._config_manager.credential_session)
        self._token_refresh_service = TokenRefreshService(
            self._config_manager,
            self._auth_session,
            transport,
            config,
        )
        self._exchange_bootstrapped = False
        # One refresh at a time: Core's refresh tokens work once, so threads
        # refreshing together with the same token failed all but the first.
        self._refresh_lock = threading.Lock()

    ##############################
    # Credentials methods
    ##############################

    def get_endpoint(self) -> str:
        """
        Return the sanitized DHCore endpoint of the current credential source.
        """
        return self._config_manager.get_endpoint()

    def get_proxy(self) -> str | None:
        """
        Get the proxy in front of the cluster, from ``DHCORE_PROXY``.
        """
        return self._config_manager.get_proxy()

    ##############################
    # Auth methods
    ##############################

    def authenticate(self, backend_request: BackendReq) -> BackendReq:
        """Return an authenticated copy of a backend request."""
        if not self._exchange_bootstrapped:
            if self._auth_session.auth_type == AuthType.EXCHANGE.value:
                self.evaluate_refresh()
            self._exchange_bootstrapped = True
        return self._auth_session.authenticate(backend_request)

    def invalidate(self, rejected: BackendReq) -> bool:
        """
        Refresh the credentials after the backend rejected them.
        """
        with self._refresh_lock:
            if self._auth_session.authenticate(rejected).headers != rejected.headers:
                return True
            return self._token_refresh_service.evaluate_refresh()

    def evaluate_refresh(self, check_token_validity: bool = False) -> bool:
        """
        Refresh the credentials under the refresh lock; see ``TokenRefreshService.evaluate_refresh``.
        """
        with self._refresh_lock:
            return self._token_refresh_service.evaluate_refresh(check_token_validity=check_token_validity)

    ###############################
    # Utility methods
    ###############################

    def get_credentials_and_config(self) -> dict:
        """
        Get current authentication credentials and configuration.
        """
        return self._config_manager.get_credentials_and_config()

    def set_current_profile(self, profile: str) -> None:
        """
        Set the current credentials profile.
        """
        self._config_manager.set_current_profile(profile)
        self._exchange_bootstrapped = False

    def get_current_profile(self) -> str:
        """
        Get the name of the current credentials profile.
        """
        return self._config_manager.current_profile
