# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.stores.client.auth.config_manager as config_manager_module
import digitalhub.stores.client.auth.credential_store as credential_store_module
from digitalhub.stores.client.auth.config_manager import ConfigManager
from digitalhub.stores.client.auth.credential_session import CredentialSession
from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.enums import (
    ConfigurationVars,
    CredentialsVars,
)
from digitalhub.utils.exceptions import ClientError


def _manager_for_profile_switch() -> ConfigManager:
    manager = ConfigManager.__new__(ConfigManager)
    manager._config = ClientConfig()
    manager._current_profile = "current"
    manager._credential_store = Mock()
    manager._configuration = {ConfigurationVars.DHCORE_ENDPOINT.value: "https://current.example.test"}
    manager._credential_session = CredentialSession({CredentialsVars.DHCORE_ACCESS_TOKEN.value: "current-token"})
    manager._in_memory = False
    return manager


def test_configuration_and_credentials_use_file_precedence(monkeypatch) -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._current_profile = "default"
    manager._credential_store = credential_store_module.CredentialStore("default")
    env_values = {
        ConfigurationVars.DHCORE_ENDPOINT.value: "https://env.example.test",
        CredentialsVars.DHCORE_ACCESS_TOKEN.value: "env-access",
        CredentialsVars.DHCORE_USER.value: "env-user",
    }
    file_values = {
        ConfigurationVars.DHCORE_ENDPOINT.value: "https://file.example.test",
        CredentialsVars.DHCORE_ACCESS_TOKEN.value: "file-access",
    }

    monkeypatch.setattr(
        credential_store_module.CredentialStore,
        "_read_env",
        staticmethod(lambda variables: {key: env_values.get(key) for key in variables}),
    )
    monkeypatch.setattr(
        credential_store_module.CredentialStore,
        "_read_file",
        lambda self, variables: {key: file_values.get(key) for key in variables},
    )

    configuration = manager._credential_store.load_configuration()
    credentials = manager._credential_store.load_credentials()

    assert configuration[ConfigurationVars.DHCORE_ENDPOINT.value] == "https://file.example.test"
    assert configuration[ConfigurationVars.DOTENV_WRITE.value] == "false"
    assert credentials[CredentialsVars.DHCORE_ACCESS_TOKEN.value] == "file-access"
    assert credentials[CredentialsVars.DHCORE_USER.value] == "env-user"


def test_eval_retry_stops_reading_file_after_environment_fallback() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._credential_session = CredentialSession({CredentialsVars.DHCORE_ACCESS_TOKEN.value: "file-access"})
    manager._credential_store = Mock()
    manager._credential_store.load_credentials.return_value = {
        CredentialsVars.DHCORE_ACCESS_TOKEN.value: "file-access",
    }
    manager._credential_store.load_credentials_from_env.return_value = {
        CredentialsVars.DHCORE_ACCESS_TOKEN.value: "env-access",
    }

    assert manager.eval_retry() is True
    assert manager.credentials[CredentialsVars.DHCORE_ACCESS_TOKEN.value] == "env-access"
    manager._credential_store.load_credentials.side_effect = AssertionError("file must not be checked again")

    assert manager.eval_retry() is False


def test_is_using_env_reflects_active_source() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._credential_session = CredentialSession({})

    assert manager.is_using_env() is False

    manager._credential_session.use_environment({})

    assert manager.is_using_env() is True


def test_set_current_profile_validates_before_switching(monkeypatch) -> None:
    manager = _manager_for_profile_switch()
    candidate_store = Mock()
    candidate_store.load_configuration.return_value = {}
    candidate_store.load_credentials.return_value = {}
    save_current_profile = Mock()
    monkeypatch.setattr(config_manager_module, "CredentialStore", Mock(return_value=candidate_store))
    monkeypatch.setattr(config_manager_module, "set_current_profile", save_current_profile)

    with pytest.raises(ClientError, match="DHCORE_ENDPOINT"):
        manager.set_current_profile("invalid")

    save_current_profile.assert_not_called()
    assert manager.current_profile == "current"
    assert manager.configuration == {ConfigurationVars.DHCORE_ENDPOINT.value: "https://current.example.test"}
    assert manager.credentials == {CredentialsVars.DHCORE_ACCESS_TOKEN.value: "current-token"}
    assert manager.is_using_env() is False


def test_set_current_profile_applies_validated_configuration_and_credentials(monkeypatch) -> None:
    manager = _manager_for_profile_switch()
    candidate_store = Mock()
    candidate_store.load_configuration.return_value = {
        ConfigurationVars.DHCORE_ENDPOINT.value: "https://new.example.test"
    }
    candidate_store.load_credentials.return_value = {CredentialsVars.DHCORE_ACCESS_TOKEN.value: "new-token"}
    save_current_profile = Mock()
    monkeypatch.setattr(config_manager_module, "CredentialStore", Mock(return_value=candidate_store))
    monkeypatch.setattr(config_manager_module, "set_current_profile", save_current_profile)

    manager.set_current_profile("new")

    save_current_profile.assert_called_once_with("new", manager._config.config_ini_path)
    assert manager.current_profile == "new"
    assert manager.configuration == {ConfigurationVars.DHCORE_ENDPOINT.value: "https://new.example.test"}
    assert manager.credentials == {CredentialsVars.DHCORE_ACCESS_TOKEN.value: "new-token"}
    assert manager.is_using_env() is False


def test_save_credentials_after_environment_fallback_keeps_memory_state() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._configuration = {ConfigurationVars.DOTENV_WRITE.value: "false"}
    manager._credential_store = Mock()
    manager._credential_store.load_credentials.side_effect = AssertionError("file must not be reloaded")
    manager._in_memory = False
    manager._credential_session = CredentialSession(
        {
            CredentialsVars.DHCORE_ACCESS_TOKEN.value: "env-access",
            CredentialsVars.S3_ACCESS_KEY_ID.value: "old-s3-access",
        }
    )
    manager._credential_session.use_environment(manager.credentials)

    manager.save_credentials(
        {
            "dhcore_access_token": "new-access",
            "aws_access_key_id": "new-s3-access",
        }
    )

    assert manager.credentials == {
        CredentialsVars.DHCORE_ACCESS_TOKEN.value: "new-access",
        CredentialsVars.S3_ACCESS_KEY_ID.value: "new-s3-access",
    }
    manager._credential_store.load_credentials.assert_not_called()


def test_save_refreshed_credentials_normalizes_backend_keys_without_mutating_input() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager.save_credentials = Mock()
    refreshed_credentials = {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "token_endpoint": "https://issuer.example/token",
        "aws_access_key_id": "new-s3-access",
    }

    manager.save_refreshed_credentials(refreshed_credentials)

    manager.save_credentials.assert_called_once_with(
        {
            "dhcore_access_token": "new-access",
            "dhcore_refresh_token": "new-refresh",
            "oauth2_token_endpoint": "https://issuer.example/token",
            "aws_access_key_id": "new-s3-access",
        }
    )
    assert refreshed_credentials == {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "token_endpoint": "https://issuer.example/token",
        "aws_access_key_id": "new-s3-access",
    }


def test_initialization_does_not_write_configuration(monkeypatch) -> None:
    monkeypatch.setattr(ConfigManager, "_read_current_profile", Mock(return_value="default"))
    store = Mock()
    store.load_configuration.return_value = {"DHCORE_ENDPOINT": "https://example.test"}
    store.load_credentials.return_value = {}
    monkeypatch.setattr(config_manager_module, "CredentialStore", Mock(return_value=store))

    manager = ConfigManager()

    assert manager._in_memory is False
    store.export_to_ini.assert_not_called()
    store.export_to_env.assert_not_called()


def test_save_credentials_persists_and_reloads() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._configuration = {ConfigurationVars.DOTENV_WRITE.value: "true"}
    manager._in_memory = False
    manager._credential_session = CredentialSession({})
    manager._credential_store = Mock()
    manager._credential_store.load_credentials.return_value = {"DHCORE_ACCESS_TOKEN": "new"}
    credentials = {"dhcore_access_token": "new"}

    manager.save_credentials(credentials)

    manager._credential_store.export_to_ini.assert_called_once_with(credentials)
    manager._credential_store.export_to_env.assert_called_once_with(credentials)
    manager._credential_store.load_credentials.assert_called_once_with()
    manager._credential_store.load_to_env.assert_called_once_with()
    assert manager.credentials == {"DHCORE_ACCESS_TOKEN": "new"}


def test_save_credentials_does_not_write_dotenv_by_default() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._configuration = {ConfigurationVars.DOTENV_WRITE.value: "false"}
    manager._in_memory = False
    manager._credential_session = CredentialSession({})
    manager._credential_store = Mock()
    manager._credential_store.load_credentials.return_value = {}

    manager.save_credentials({"dhcore_access_token": "new"})

    manager._credential_store.export_to_ini.assert_called_once_with({"dhcore_access_token": "new"})
    manager._credential_store.export_to_env.assert_not_called()
    manager._credential_store.load_credentials.assert_called_once_with()
    # A .env the SDK did not write is not loaded into os.environ.
    manager._credential_store.load_to_env.assert_not_called()


def test_save_credentials_updates_in_memory_without_persistence() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._in_memory = True
    manager._credential_session = CredentialSession({})
    manager._credential_store = Mock()

    manager.save_credentials({"dhcore_access_token": "new"})

    assert manager.credentials == {"DHCORE_ACCESS_TOKEN": "new"}
    manager._credential_store.export_to_ini.assert_not_called()
    manager._credential_store.export_to_env.assert_not_called()


def test_save_credentials_falls_back_to_memory_when_file_is_unwritable() -> None:
    manager = ConfigManager.__new__(ConfigManager)
    manager._in_memory = False
    manager._credential_session = CredentialSession({})
    manager._credential_store = Mock()
    manager._credential_store.export_to_ini.side_effect = ClientError("unwritable")

    manager.save_credentials({"dhcore_access_token": "new"})

    assert manager._in_memory is True
    assert manager.credentials == {"DHCORE_ACCESS_TOKEN": "new"}
    manager._credential_store.export_to_env.assert_not_called()
