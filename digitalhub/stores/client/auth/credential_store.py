# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from digitalhub.stores.client.auth.file_module import (
    load_file,
    write_dotenv,
    write_file,
)
from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialsVars
from digitalhub.utils.generic_utils import list_enum
from digitalhub.utils.logger.logger import get_logger

logger = get_logger(__name__)


class CredentialStore:
    """Load configuration and credentials from the supported local sources."""

    def __init__(self, profile: str, config: ClientConfig | None = None) -> None:
        config = config if config is not None else ClientConfig()
        self._profile = profile
        self._ini_file = config.config_ini_path
        self._dotenv_file = Path(config.config_env_path)

    def load_configuration(self) -> dict[str, Any]:
        """Load configuration, file values over env values; ``DOTENV_WRITE`` defaults to "false"."""
        configuration = self._load(ConfigurationVars)
        if configuration[ConfigurationVars.DOTENV_WRITE.value] is None:
            configuration[ConfigurationVars.DOTENV_WRITE.value] = "false"
        return configuration

    def load_credentials(self) -> dict[str, Any]:
        """Load credentials with file values taking precedence over env values."""
        return self._load(CredentialsVars)

    def load_credentials_from_env(self) -> dict[str, Any]:
        """Load credentials from environment variables only."""
        return self._read_env(list_enum(CredentialsVars))

    def export_to_ini(self, variables: dict) -> None:
        """Write credentials/configuration to the active profile."""
        write_file(variables, self._profile, self._ini_file)

    def export_to_env(self, variables: dict) -> None:
        """Write credentials/configuration to the dotenv file."""
        try:
            write_dotenv(variables, self._dotenv_file)
        except OSError:
            logger.debug("Failed to write credentials to .env file.")

    def load_to_env(self) -> None:
        """Load credentials/configuration from the dotenv file into the environment."""
        try:
            load_dotenv(self._dotenv_file, verbose=True, override=True)
        except OSError:
            logger.debug("Failed to load credentials from .env file.")

    def _load(self, variables: type[ConfigurationVars | CredentialsVars]) -> dict[str, Any]:
        keys = list_enum(variables)
        env_values = self._read_env(keys)
        file_values = self._read_file(keys)
        return {**env_values, **{key: value for key, value in file_values.items() if value is not None}}

    @staticmethod
    def _read_env(variables: list[str]) -> dict[str, Any]:
        return {variable: os.getenv(variable) for variable in variables}

    def _read_file(self, variables: list[str]) -> dict[str, Any]:
        file = load_file(self._ini_file)
        return {variable: file.get(self._profile, variable, fallback=None) for variable in variables}
