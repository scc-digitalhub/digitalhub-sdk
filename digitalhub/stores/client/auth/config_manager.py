# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from digitalhub.stores.client.auth.credential_session import CredentialSession
from digitalhub.stores.client.auth.credential_store import CredentialStore
from digitalhub.stores.client.auth.file_module import (
    find_config_file,
    load_file,
    load_profile,
    set_current_profile,
)
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialSource, SetCreds
from digitalhub.stores.client.common.utils import sanitize_endpoint
from digitalhub.utils.exceptions import ClientError
from digitalhub.utils.logger.logger import get_logger

logger = get_logger(__name__)


class ConfigManager:
    """
    Manages credentials and configuration for DHCore client.

    The credentials file is looked up when the manager is built, at the first
    request of the session, so ``DH_CONFIG`` set after import applies.
    """

    def __init__(self) -> None:
        self._ini_file = find_config_file()
        self._current_profile = self._read_current_profile(self._ini_file)
        self._credential_store = CredentialStore(self._current_profile, self._ini_file)
        self._configuration: dict[str, Any] = self._credential_store.load_configuration()
        self._credential_session = CredentialSession(self._credential_store.load_credentials())
        self._validate(self._configuration)
        self._in_memory: bool = False

    @staticmethod
    def _read_current_profile(ini_file: Path) -> str:
        """Read the current credentials profile name."""
        profile = os.getenv(SetCreds.DH_PROFILE.value)
        if profile is not None:
            return profile

        try:
            file = load_file(ini_file)
            return load_profile(file)
        except ClientError:
            pass

        return SetCreds.DEFAULT.value

    def set_current_profile(self, profile: str) -> None:
        """Set the current credentials profile name."""
        if self._in_memory:
            raise ClientError("Cannot set profile when configuration is in-memory only.")

        credential_store = CredentialStore(profile, self._ini_file)
        configuration = credential_store.load_configuration()
        credentials = credential_store.load_credentials()
        self._validate(configuration)

        set_current_profile(profile, self._ini_file)
        self._current_profile = profile
        self._credential_store = credential_store
        self._configuration = configuration
        self._credential_session.use_file(credentials)

    def get_endpoint(self) -> str:
        """Get the configured DHCore backend endpoint."""
        endpoint = self._configuration[ConfigurationVars.DHCORE_ENDPOINT.value]
        return sanitize_endpoint(endpoint)

    def get_proxy(self) -> str | None:
        """Get the proxy in front of the cluster, published by Core as ``dhcore_proxy``."""
        proxy = self._configuration.get(ConfigurationVars.DHCORE_PROXY.value)
        return sanitize_endpoint(proxy) if proxy is not None else None

    def eval_retry(self) -> bool:
        """Switch to the file credentials if they changed, else to the environment ones; False if those are in use."""
        if self.is_using_env():
            logger.debug("Credential source is already environment variables; stopping the refresh cycle.")
            return False

        self._credential_session.retry(
            self._credential_store.load_credentials(),
            self._credential_store.load_credentials_from_env(),
        )
        if self.is_using_env():
            logger.debug("File credential retry did not resolve authentication; switching to environment variables.")
        else:
            logger.debug("File credentials changed; reloading credentials from the active profile.")
        return True

    def save_credentials(self, variables: dict) -> None:
        """Save refreshed credentials to the active storage."""
        credentials = {key.upper(): value for key, value in variables.items()}
        if self._in_memory:
            logger.debug("Persisting refreshed credentials in memory only.")
            self._credential_session.update(credentials)
            return

        try:
            self._credential_store.export_to_ini(variables)
        except ClientError:
            self._in_memory = True
            self._credential_session.update(credentials)
            logger.warning("Credential persistence failed; refreshed credentials will remain in memory only.")
            return

        write_dotenv = self._configuration[ConfigurationVars.DOTENV_WRITE.value].strip().lower() == "true"
        if write_dotenv:
            self._credential_store.export_to_env(variables)
        if self.is_using_env():
            self._credential_session.update(credentials)
            logger.debug("Persisted refreshed credentials and kept environment credentials active in memory.")
        else:
            self._credential_session.use_file(self._credential_store.load_credentials())
            logger.debug("Persisted refreshed credentials and reloaded the active file profile.")
        # Only a .env the SDK has just written goes into os.environ: any other
        # .env (by default ~/.env) would override the application's variables.
        if write_dotenv:
            self._credential_store.load_to_env()

    def save_refreshed_credentials(self, credentials: dict[str, Any]) -> None:
        """Normalize credentials returned by the auth server and persist them."""
        storage_keys = {
            "refresh_token": "dhcore_refresh_token",
            "access_token": "dhcore_access_token",
            "client_id": "dhcore_client_id",
            "issuer": "dhcore_issuer",
            "token_endpoint": "oauth2_token_endpoint",
        }
        self.save_credentials({storage_keys.get(key, key): value for key, value in credentials.items()})

    def get_credentials_and_config(self) -> dict:
        """Get current authentication credentials and configuration."""
        return {**self._configuration, **self.credentials}

    @staticmethod
    def _validate(configuration: dict[str, Any]) -> None:
        """Validate if all required keys are present in the configuration."""
        if configuration.get(ConfigurationVars.DHCORE_ENDPOINT.value) is None:
            raise ClientError(f"Required configuration key '{ConfigurationVars.DHCORE_ENDPOINT.value}' is missing.")

    @property
    def current_profile(self) -> str:
        return self._current_profile

    def is_using_env(self) -> bool:
        """Return whether environment variables are the active credential source."""
        return self._credential_session.source is CredentialSource.ENV

    @property
    def credential_session(self) -> CredentialSession:
        return self._credential_session

    @property
    def configuration(self) -> dict:
        return self._configuration

    @property
    def credentials(self) -> dict:
        return self._credential_session.credentials
