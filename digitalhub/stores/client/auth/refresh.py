# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.constants import (
    API_AUTH_CHECK,
    OAUTH2_GRANT_TYPE,
    OAUTH2_SCOPE,
    PAT_GRANT_TYPE,
    PAT_SCOPE,
    PAT_SUBJECT_TOKEN_TYPE,
    WELL_KNOWN_OPENID_CONFIGURATION,
)
from digitalhub.stores.client.common.enums import (
    AuthType,
    ConfigurationVars,
    CredentialsVars,
    OpsType,
)
from digitalhub.stores.client.common.utils import sanitize_endpoint, with_default_timeout
from digitalhub.stores.client.http.errors import raise_for_response_error
from digitalhub.stores.client.http.request import BackendReq
from digitalhub.stores.client.http.response import parse_response_json
from digitalhub.utils.exceptions import BackendError, ClientError
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from requests import Response

    from digitalhub.stores.client.auth.auth_session import AuthSession
    from digitalhub.stores.client.auth.config_manager import ConfigManager
    from digitalhub.stores.client.http.transport import HttpTransport

logger = get_logger(__name__)


class TokenRefreshService:
    """
    Refreshes the credentials: OAuth2 refresh tokens and personal access token exchange.
    """

    def __init__(
        self,
        config_manager: ConfigManager,
        auth_session: AuthSession,
        transport: HttpTransport,
        config: ClientConfig | None = None,
    ) -> None:
        self._config_manager = config_manager
        self._auth_session = auth_session
        self._transport = transport
        self._config = config if config is not None else ClientConfig()

    def _send(self, backend_request: BackendReq) -> Response:
        """Send an auth request with the configured timeout."""
        return self._transport.execute(with_default_timeout(backend_request, self._config.http_timeout))

    def refresh_credentials(self) -> None:
        """
        Exchange a personal access token or refresh the OAuth2 tokens, and save the new credentials to file.
        """
        if not self._auth_session.is_refreshable():
            raise ClientError(f"Auth type {self._auth_session.auth_type} does not support refresh.")

        logger.debug(f"Starting creds refresh with auth type '{self._auth_session.auth_type}'.")

        creds = self._config_manager.get_credentials_and_config()
        if (url := creds.get(ConfigurationVars.OAUTH2_TOKEN_ENDPOINT.value)) is None:
            url = self._get_refresh_endpoint()
        url = sanitize_endpoint(url)
        logger.debug("Refresh endpoint resolved; sending creds refresh request.")

        response = self._evaluate_auth_flow(url, creds)
        raise_for_response_error(response)

        refreshed_credentials = parse_response_json(response)
        logger.debug(f"Refresh request succeeded; persisting fields: {sorted(refreshed_credentials)}")

        self._config_manager.save_refreshed_credentials(refreshed_credentials)

        logger.debug("Creds refresh completed successfully.")

    def evaluate_refresh(self, check_token_validity: bool = False) -> bool:
        """
        Refresh the active credentials and report whether a refresh or fallback succeeded.

        With ``check_token_validity``, a valid access token returns False without a refresh.
        Otherwise the refresh is tried up to the configured maximum, switching credential
        sources when the retry policy allows it. True means the credentials were refreshed or a
        valid environment access token was confirmed; False means no refresh was needed, or the
        fallback credentials can be neither refreshed nor used.
        """
        if check_token_validity:
            if self._test_token_validity():
                logger.debug("Current token is valid, no refresh needed.")
                return False
            logger.debug("Current token is invalid or expired, attempting refresh.")

        max_attempts = self._config.max_refresh_attempts

        for attempt in range(1, max_attempts + 1):
            logger.debug(f"Starting creds refresh attempt {attempt}.")
            try:
                self.refresh_credentials()
            except (BackendError, ClientError) as error:
                logger.debug(
                    f"Creds refresh attempt {attempt} failed with {type(error).__name__}; evaluating fallback.",
                    exc_info=True,
                )
                if attempt == max_attempts:
                    logger.debug(f"Creds refresh stopped after max attempts ({max_attempts}).")
                    raise

                should_retry = self._config_manager.eval_retry()
                logger.debug(f"Creds refresh fallback decision after attempt {attempt}: {should_retry}.")
                if not should_retry:
                    logger.debug(f"Creds refresh stopped after attempt {attempt}.")
                    raise

                # eval_retry() refuses when environment credentials were already in
                # use, so a retry from here on means a switch to them.
                if self._config_manager.is_using_env():
                    match self._auth_session.auth_type:
                        case AuthType.EXCHANGE.value:
                            continue
                        case AuthType.OAUTH2.value:
                            if self._test_token_validity():
                                logger.debug("Env access token is valid; skipping refresh.")
                                return True
                        case AuthType.ACCESS_TOKEN.value:
                            if self._test_token_validity():
                                logger.debug("Env access token is valid; skipping refresh.")
                                return True
                            logger.debug("Env access token is invalid and there is no refresh token.")
                            return False
                        case _:
                            logger.debug("Env creds are not refreshable; stopping refresh fallback.")
                            return False
            else:
                logger.debug(f"Creds refresh attempt {attempt} succeeded.")
                return True

        # Not reached: max_refresh_attempts is at least 1, and the last attempt returns or raises.
        raise ClientError("Creds refresh ended without a result.")

    def _test_token_validity(self) -> bool:
        """
        Test the validity of the current access token.
        """
        url = self._config_manager.get_endpoint() + API_AUTH_CHECK
        backend_request = self._auth_session.authenticate(BackendReq("GET", url, operation=OpsType.AUTH_VALIDATE))
        response = self._send(backend_request)

        return response.status_code == 200

    def _evaluate_auth_flow(self, url: str, creds: dict) -> Response:
        """
        Execute appropriate OAuth2 flow based on authentication type.
        """
        if (client_id := creds.get(ConfigurationVars.DHCORE_CLIENT_ID.value)) is None:
            raise ClientError("Client id not set.")

        match self._auth_session.auth_type:
            case AuthType.OAUTH2.value:
                data = {
                    "client_id": client_id,
                    "refresh_token": creds.get(CredentialsVars.DHCORE_REFRESH_TOKEN.value),
                    "grant_type": OAUTH2_GRANT_TYPE,
                    "scope": OAUTH2_SCOPE,
                }
            case AuthType.EXCHANGE.value:
                data = {
                    "client_id": client_id,
                    "subject_token": creds.get(CredentialsVars.DHCORE_PERSONAL_ACCESS_TOKEN.value),
                    "subject_token_type": PAT_SUBJECT_TOKEN_TYPE,
                    "grant_type": PAT_GRANT_TYPE,
                    "scope": PAT_SCOPE,
                }
            case _:
                raise ClientError(f"Unsupported authentication type: {self._auth_session.auth_type}")

        # requests sends a dict as a form, with its content type.
        return self._send(BackendReq("POST", url, operation=OpsType.AUTH_REFRESH, data=data, authenticate=False))

    def _get_refresh_endpoint(self) -> str:
        """
        Return the OAuth2 token endpoint read from the issuer's ``/.well-known/openid-configuration``.
        """
        endpoint_issuer = self._config_manager.configuration.get(ConfigurationVars.DHCORE_ISSUER.value)

        if endpoint_issuer is None:
            raise ClientError("Issuer endpoint not set.")

        url = sanitize_endpoint(endpoint_issuer) + WELL_KNOWN_OPENID_CONFIGURATION
        response = self._send(BackendReq("GET", url, operation=OpsType.AUTH_DISCOVERY, authenticate=False))

        raise_for_response_error(response)
        discovery = parse_response_json(response)
        token_endpoint = discovery.get("token_endpoint") if isinstance(discovery, dict) else None
        if not isinstance(token_endpoint, str) or not token_endpoint.strip():
            raise ClientError("Token endpoint not set.")
        return token_endpoint
