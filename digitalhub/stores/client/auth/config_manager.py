# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, ClassVar

from digitalhub.stores.client.auth.credential_session import CredentialSession
from digitalhub.stores.client.auth.credential_store import CredentialStore
from digitalhub.stores.client.auth.file_module import (
    load_file,
    load_profile,
    set_current_profile,
)
from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.constants import DHCORE_PREFIX, OAUTH2_PREFIX
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialSource, CredentialsVars, SetCreds
from digitalhub.stores.client.common.utils import sanitize_endpoint
from digitalhub.utils.exceptions import ClientError
from digitalhub.utils.generic_utils import list_enum
from digitalhub.utils.logger.logger import get_logger

logger = get_logger(__name__)


class ConfigManager:
    """Manages credentials and configuration for DHCore client."""

    keys: ClassVar[list[str]] = [*list_enum(ConfigurationVars), *list_enum(CredentialsVars)]

    def __init__(self, config: ClientConfig | None = None) -> None:
        self._config = config if config is not None else ClientConfig()
        self._current_profile = self._read_current_profile(self._config.config_ini_path)
        self._credential_store = CredentialStore(self._current_profile, self._config)
        self._configuration: dict[str, Any] = self.load_configuration()
        self._credential_session = CredentialSession(self.load_credentials())
        self._validate(self._configuration, self.credentials)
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

        credential_store = CredentialStore(profile, self._config)
        configuration = self._apply_configuration_defaults(credential_store.load_configuration())
        credentials = credential_store.load_credentials()
        self._validate(configuration, credentials)

        set_current_profile(profile, self._config.config_ini_path)
        self._current_profile = profile
        self._credential_store = credential_store
        self._configuration = configuration
        self._credential_session.use_file(credentials)

    def load_configuration(self) -> dict[str, Any]:
        """Load configuration with file > env precedence."""
        return self._apply_configuration_defaults(self._credential_store.load_configuration())

    @staticmethod
    def _apply_configuration_defaults(configuration: dict[str, Any]) -> dict[str, Any]:
        if configuration.get(ConfigurationVars.DOTENV_WRITE.value) is None:
            configuration[ConfigurationVars.DOTENV_WRITE.value] = "false"
        return configuration

    def get_endpoint(self) -> str:
        """Get the configured DHCore backend endpoint."""
        endpoint = self._configuration[ConfigurationVars.DHCORE_ENDPOINT.value]
        return sanitize_endpoint(endpoint)

    def get_proxy(self) -> str | None:
        """Get the proxy in front of the cluster, published by Core as ``dhcore_proxy``."""
        proxy = self._configuration.get(ConfigurationVars.DHCORE_PROXY.value)
        return sanitize_endpoint(proxy) if proxy is not None else None

    def load_credentials(self) -> dict[str, Any]:
        """Load credentials with file > env precedence."""
        return self._credential_store.load_credentials()

    def reload_credentials(self) -> None:
        """Reload credentials from environment and file."""
        self._credential_session.use_file(self.load_credentials())

    def eval_retry(self) -> bool:
        """Evaluate credentials reload based on retry logic."""
        if self.is_using_env():
            logger.debug("Credential source is already environment variables; stopping the refresh cycle.")
            return False

        should_retry = self._credential_session.retry(
            self.load_credentials(),
            self._credential_store.load_credentials_from_env(),
        )
        if self.credential_source is CredentialSource.FILE:
            logger.debug("File credentials changed; reloading credentials from the active profile.")
        else:
            logger.debug("File credential retry did not resolve authentication; switching to environment variables.")
        return should_retry

    def export_to_ini(self, variables: dict) -> None:
        """Write credentials/configuration to the .dhcore file."""
        self._credential_store.export_to_ini(variables)

    def export_to_env(self, variables: dict) -> None:
        """Write credentials/configuration to the .env file."""
        self._credential_store.export_to_env(variables)

    def load_to_env(self) -> None:
        """Load credentials/configuration to environment variables."""
        self._credential_store.load_to_env()

    def save_credentials(self, variables: dict) -> None:
        """Save refreshed credentials to the active storage."""
        if self._in_memory:
            logger.debug("Persisting refreshed credentials in memory only.")
            self._credential_session.update({key.upper(): value for key, value in variables.items()})
            return

        try:
            self.export_to_ini(variables)
        except (ClientError, OSError):
            self._in_memory = True
            self._credential_session.update({key.upper(): value for key, value in variables.items()})
            logger.warning("Credential persistence failed; refreshed credentials will remain in memory only.")
            return

        write_dotenv = (
            str(self._configuration.get(ConfigurationVars.DOTENV_WRITE.value, "false")).strip().lower() == "true"
        )
        if write_dotenv:
            self.export_to_env(variables)
        if self.is_using_env():
            self._credential_session.update({key.upper(): value for key, value in variables.items()})
            logger.debug("Persisted refreshed credentials and kept environment credentials active in memory.")
        else:
            self.reload_credentials()
            logger.debug("Persisted refreshed credentials and reloaded the active file profile.")
        # Only a .env the SDK has just written goes into os.environ: any other
        # .env (by default ~/.env) would override the application's variables.
        if write_dotenv:
            self.load_to_env()

    def save_refreshed_credentials(self, credentials: dict[str, Any]) -> None:
        """Normalize credentials returned by the auth server and persist them."""
        normalized_credentials = dict(credentials)
        for key in [
            CredentialsVars.DHCORE_REFRESH_TOKEN.value,
            CredentialsVars.DHCORE_ACCESS_TOKEN.value,
            ConfigurationVars.DHCORE_CLIENT_ID.value,
            ConfigurationVars.DHCORE_ISSUER.value,
            ConfigurationVars.OAUTH2_TOKEN_ENDPOINT.value,
        ]:
            prefix = OAUTH2_PREFIX if key == ConfigurationVars.OAUTH2_TOKEN_ENDPOINT.value else DHCORE_PREFIX
            storage_key = key.lower()
            response_key = storage_key.removeprefix(prefix)
            if response_key in normalized_credentials:
                normalized_credentials[storage_key] = normalized_credentials.pop(response_key)

        self.save_credentials(normalized_credentials)

    def get_credentials_and_config(self) -> dict:
        """Get current authentication credentials and configuration."""
        return {**self._configuration, **self.credentials}

    @staticmethod
    def _validate(configuration: dict[str, Any], credentials: dict[str, Any]) -> None:
        """Validate if all required keys are present in the configuration."""
        required_keys = [ConfigurationVars.DHCORE_ENDPOINT.value]
        current_keys = {**configuration, **credentials}
        for key in required_keys:
            if current_keys.get(key) is None:
                raise ClientError(f"Required configuration key '{key}' is missing.")

    @property
    def current_profile(self) -> str:
        return self._current_profile

    @property
    def credential_source(self) -> CredentialSource:
        return self._credential_session.source

    def is_using_env(self) -> bool:
        """Return whether environment variables are the active credential source."""
        return self.credential_source is CredentialSource.ENV

    @property
    def credential_session(self) -> CredentialSession:
        return self._credential_session

    @property
    def configuration(self) -> dict:
        return self._configuration

    @property
    def credentials(self) -> dict:
        return self._credential_session.credentials
