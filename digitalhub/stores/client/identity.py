# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
import threading
import typing
from base64 import b64encode
from typing import Any

from dotenv import load_dotenv

from digitalhub.stores.client import config_file
from digitalhub.stores.client.common.constants import (
    API_AUTH_CHECK,
    OAUTH2_GRANT_TYPE,
    OAUTH2_SCOPE,
    PAT_GRANT_TYPE,
    PAT_SCOPE,
    PAT_SUBJECT_TOKEN_TYPE,
    WELL_KNOWN_OPENID_CONFIGURATION,
)
from digitalhub.stores.client.common.enums import AuthType, ConfigurationVars, CredentialsVars, OpsType
from digitalhub.stores.client.http import parse_response_json, raise_for_response_error
from digitalhub.utils.exceptions import BackendError, ClientError
from digitalhub.utils.generic_utils import list_enum
from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.uri_utils import has_remote_scheme

if typing.TYPE_CHECKING:
    from digitalhub.stores.client.http import HttpTransport

logger = get_logger(__name__)

CONFIGURATION_NAMES = list_enum(ConfigurationVars)
CREDENTIAL_NAMES = list_enum(CredentialsVars)

ENDPOINT = ConfigurationVars.DHCORE_ENDPOINT.value
ACCESS_TOKEN = CredentialsVars.DHCORE_ACCESS_TOKEN.value
REFRESH_TOKEN = CredentialsVars.DHCORE_REFRESH_TOKEN.value
PERSONAL_ACCESS_TOKEN = CredentialsVars.DHCORE_PERSONAL_ACCESS_TOKEN.value
USER = CredentialsVars.DHCORE_USER.value
PASSWORD = CredentialsVars.DHCORE_PASSWORD.value

# Names under which the fields of a token response are saved.
TOKEN_RESPONSE_KEYS = {
    "refresh_token": "dhcore_refresh_token",
    "access_token": "dhcore_access_token",
    "client_id": "dhcore_client_id",
    "issuer": "dhcore_issuer",
    "token_endpoint": "oauth2_token_endpoint",
}


def _auth_type(credentials: dict[str, Any]) -> AuthType:
    """Return the kind of authentication the credentials allow."""
    if credentials[PERSONAL_ACCESS_TOKEN] is not None:
        return AuthType.EXCHANGE
    if credentials[ACCESS_TOKEN] is not None:
        return AuthType.OAUTH2 if credentials[REFRESH_TOKEN] is not None else AuthType.ACCESS_TOKEN
    if credentials[USER] is not None and credentials[PASSWORD] is not None:
        return AuthType.BASIC
    return AuthType.NO_AUTH


def _sanitize_endpoint(endpoint: str) -> str:
    """Return the endpoint without spaces and trailing slash; it must start with http:// or https://."""
    endpoint = endpoint.strip()
    if not has_remote_scheme(endpoint):
        raise ClientError("Invalid endpoint scheme. Must start with http:// or https://.")
    return endpoint.removesuffix("/")


class Identity:
    """
    The user's identity on Core: a profile of the credentials file, over the environment variables.

    It authenticates requests with a bearer token or basic auth, and exchanges a personal access
    token at the first request. When Core rejects the credentials it refreshes them, one thread at
    a time because Core's refresh tokens work once. If the refresh fails it moves to the file
    credentials, if the file changed since it was read, else to the environment ones, if there are
    any and they differ. Refreshed credentials are kept in memory, and saved to the file if it can be
    written. The transport is used only for the auth requests, and is not owned.
    """

    def __init__(self, transport: HttpTransport) -> None:
        self._transport = transport
        self._ini_file = config_file.find_config_file()
        self._profile = config_file.read_current_profile(self._ini_file)
        self._configuration = self._read_configuration(self._profile)
        self._file_credentials = self._read(self._profile, CREDENTIAL_NAMES)
        self._credentials: dict[str, Any] = dict(self._file_credentials)
        self._exchanged = False
        self._lock = threading.Lock()

    ##############################
    # Client methods
    ##############################

    def get_endpoint(self) -> str:
        """Return the Core endpoint of the profile."""
        return _sanitize_endpoint(self._configuration[ENDPOINT])

    def get_proxy(self) -> str | None:
        """Return the proxy in front of the cluster, from ``DHCORE_PROXY``, if set."""
        proxy = self._configuration.get(ConfigurationVars.DHCORE_PROXY.value)
        return None if proxy is None else _sanitize_endpoint(proxy)

    def authenticate(self) -> dict[str, str]:
        """Return the headers carrying the credentials; the first call exchanges the personal access token, if any."""
        if not self._exchanged:
            if _auth_type(self._credentials) is AuthType.EXCHANGE:
                self.refresh()
            self._exchanged = True
        return self._headers()

    def invalidate(self, rejected: dict[str, str], check_token_validity: bool = False) -> bool:
        """
        Refresh the rejected credentials, given as the headers ``authenticate`` returned.

        True if the request can be sent again, False if no credentials work. With ``check_token_validity``,
        credentials Core still accepts are kept and give False: someone else rejected the request.
        """
        with self._lock:
            if self._headers() != rejected:
                return True
            try:
                return self._refresh(check_token_validity)
            except (BackendError, ClientError) as error:
                logger.warning(f"Core rejected the credentials, and they could not be refreshed: {error}")
                return False

    ##############################
    # Credentials methods
    ##############################

    def refresh(self, check_token_validity: bool = False) -> bool:
        """
        Refresh the credentials; True if they were refreshed or other valid credentials were found.

        With ``check_token_validity``, a valid access token returns False without a refresh.
        """
        with self._lock:
            return self._refresh(check_token_validity)

    def get_credentials_and_config(self) -> dict:
        """Return the configuration and the credentials in use."""
        return {**self._configuration, **self._credentials}

    def get_current_profile(self) -> str:
        """Return the name of the profile in use."""
        return self._profile

    def set_current_profile(self, profile: str) -> None:
        """Move to another profile and make it the current one of the credentials file."""
        configuration = self._read_configuration(profile)
        credentials = self._read(profile, CREDENTIAL_NAMES)
        config_file.set_current_profile(self._ini_file, profile)
        self._profile = profile
        self._configuration = configuration
        self._file_credentials = credentials
        self._credentials = dict(credentials)
        self._exchanged = False

    ##############################
    # Private methods
    ##############################

    def _read(self, profile: str, names: list[str]) -> dict[str, Any]:
        """Read variables from a profile of the file, and from the environment where the file has none."""
        file_values = config_file.read_profile(self._ini_file, profile, names)
        return {name: os.getenv(name) if file_values[name] is None else file_values[name] for name in names}

    def _read_configuration(self, profile: str) -> dict[str, Any]:
        """Read the configuration of a profile; the endpoint is required and ``DOTENV_WRITE`` defaults to "false"."""
        configuration = self._read(profile, CONFIGURATION_NAMES)
        if configuration[ConfigurationVars.DOTENV_WRITE.value] is None:
            configuration[ConfigurationVars.DOTENV_WRITE.value] = "false"
        if configuration[ENDPOINT] is None:
            raise ClientError(f"Required configuration key '{ENDPOINT}' is missing.")
        return configuration

    def _headers(self) -> dict[str, str]:
        """Return the ``Authorization`` header of a bearer token or of basic auth, as the credentials allow."""
        match _auth_type(self._credentials):
            case AuthType.EXCHANGE | AuthType.OAUTH2 | AuthType.ACCESS_TOKEN:
                return {"Authorization": f"Bearer {self._credentials[ACCESS_TOKEN]}"}
            case AuthType.BASIC:
                user_password = f"{self._credentials[USER]}:{self._credentials[PASSWORD]}".encode("latin1")
                return {"Authorization": f"Basic {b64encode(user_password).decode()}"}
        return {}

    def _refresh(self, check_token_validity: bool = False) -> bool:
        """
        Refresh the credentials, or move to other credentials if that fails; the caller holds the lock.

        Other credentials are kept if Core accepts them, else refreshed if they can be; False if they can be neither.
        """
        if check_token_validity and self._token_is_valid():
            return False
        try:
            self._refresh_tokens()
            return True
        except (BackendError, ClientError):
            logger.debug("Credentials refresh failed; looking for other credentials.", exc_info=True)
            if not self._switch_credentials():
                raise
        auth_type = _auth_type(self._credentials)
        if auth_type in (AuthType.OAUTH2, AuthType.ACCESS_TOKEN, AuthType.BASIC) and self._token_is_valid():
            return True
        if auth_type not in (AuthType.OAUTH2, AuthType.EXCHANGE):
            return False
        self._refresh_tokens()
        return True

    def _switch_credentials(self) -> bool:
        """
        Move to the file credentials if the file changed since it was read, else to the environment
        ones if there are any and they differ from those in use; False if neither.
        """
        file_credentials = self._read(self._profile, CREDENTIAL_NAMES)
        if file_credentials != self._file_credentials:
            self._file_credentials = file_credentials
            self._credentials = dict(file_credentials)
            return True
        env_credentials = {name: os.getenv(name) for name in CREDENTIAL_NAMES}
        if env_credentials != self._credentials and _auth_type(env_credentials) is not AuthType.NO_AUTH:
            self._credentials = env_credentials
            return True
        return False

    def _refresh_tokens(self) -> None:
        """Exchange the personal access token or refresh the OAuth2 tokens, and save the new credentials."""
        auth_type = _auth_type(self._credentials)
        if auth_type not in (AuthType.OAUTH2, AuthType.EXCHANGE):
            raise ClientError(f"Auth type {auth_type.value} does not support refresh.")
        values = self.get_credentials_and_config()
        url = self._token_endpoint(values)
        if (client_id := values.get(ConfigurationVars.DHCORE_CLIENT_ID.value)) is None:
            raise ClientError("Client id not set.")
        if auth_type is AuthType.OAUTH2:
            data = {
                "client_id": client_id,
                "refresh_token": values.get(REFRESH_TOKEN),
                "grant_type": OAUTH2_GRANT_TYPE,
                "scope": OAUTH2_SCOPE,
            }
        else:
            data = {
                "client_id": client_id,
                "subject_token": values.get(PERSONAL_ACCESS_TOKEN),
                "subject_token_type": PAT_SUBJECT_TOKEN_TYPE,
                "grant_type": PAT_GRANT_TYPE,
                "scope": PAT_SCOPE,
            }
        response = self._transport.send("POST", url, OpsType.AUTH_REFRESH, data=data)
        raise_for_response_error(response)
        self._save(parse_response_json(response))

    def _token_endpoint(self, values: dict) -> str:
        """Return the OAuth2 token endpoint: the configured one, else the one the issuer publishes."""
        url = values.get(ConfigurationVars.OAUTH2_TOKEN_ENDPOINT.value)
        if url is None:
            issuer = self._configuration.get(ConfigurationVars.DHCORE_ISSUER.value)
            if issuer is None:
                raise ClientError("Issuer endpoint not set.")
            discovery_url = _sanitize_endpoint(issuer) + WELL_KNOWN_OPENID_CONFIGURATION
            response = self._transport.send("GET", discovery_url, OpsType.AUTH_DISCOVERY)
            raise_for_response_error(response)
            discovery = parse_response_json(response)
            url = discovery.get("token_endpoint") if isinstance(discovery, dict) else None
            if not isinstance(url, str) or not url.strip():
                raise ClientError("Token endpoint not set.")
        return _sanitize_endpoint(url)

    def _token_is_valid(self) -> bool:
        """Return whether Core accepts the current credentials."""
        url = self.get_endpoint() + API_AUTH_CHECK
        return self._transport.send("GET", url, OpsType.AUTH_VALIDATE, headers=self._headers()).status_code == 200

    def _save(self, token_response: dict[str, Any]) -> None:
        """
        Keep the credentials of a token response in memory, and save them to the profile if the file can be written.

        The configuration in the response, such as the client id, applies at once. With ``DOTENV_WRITE``
        the credentials also go to the ``.env`` next to the file, which is then loaded into the environment:
        only that ``.env``, because any other would override the application's variables.
        """
        variables = {TOKEN_RESPONSE_KEYS.get(key, key): value for key, value in token_response.items()}
        values = {key.upper(): value for key, value in variables.items()}
        self._configuration.update({key: value for key, value in values.items() if key in CONFIGURATION_NAMES})
        self._credentials.update({key: value for key, value in values.items() if key in CREDENTIAL_NAMES})
        try:
            config_file.write_profile(self._ini_file, self._profile, variables)
        except ClientError as error:
            logger.warning(f"Refreshed credentials kept in memory only: {error}")
            return
        if self._configuration[ConfigurationVars.DOTENV_WRITE.value].strip().lower() == "true":
            dotenv_file = self._ini_file.parent / ".env"
            config_file.write_dotenv(dotenv_file, variables)
            try:
                load_dotenv(dotenv_file, verbose=True, override=True)
            except OSError:
                logger.debug("Failed to load credentials from .env file.")
        self._file_credentials = self._read(self._profile, CREDENTIAL_NAMES)
