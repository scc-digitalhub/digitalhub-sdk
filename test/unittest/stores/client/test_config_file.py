# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import os
import stat
import sys
from configparser import ConfigParser
from pathlib import Path

import pytest
from dotenv import dotenv_values

from digitalhub.stores.client import config_file
from digitalhub.stores.client.common.enums import ConfigurationVars
from digitalhub.utils.exceptions import ClientError


def _read(ini_file: Path) -> ConfigParser:
    file = ConfigParser(interpolation=None)
    file.read(ini_file)
    return file


def test_write_dotenv_preserves_unrelated_values(tmp_path) -> None:
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text("UNRELATED=keep\nDHCORE_ACCESS_TOKEN=old\n")
    config_file.write_dotenv(dotenv_file, {"dhcore_access_token": "new", "dhcore_refresh_token": None})

    assert dotenv_values(dotenv_file) == {
        "UNRELATED": "keep",
        "DHCORE_ACCESS_TOKEN": "new",
    }
    if os.name != "nt":
        assert stat.S_IMODE(dotenv_file.stat().st_mode) == 0o600


def test_write_dotenv_only_logs_a_failure(tmp_path) -> None:
    config_file.write_dotenv(tmp_path / "missing" / ".env", {"dhcore_access_token": "new"})

    assert list(tmp_path.iterdir()) == []


def test_write_profile_preserves_percent_in_credential(tmp_path) -> None:
    ini_file = tmp_path / ".dhcore.ini"
    credential = "olD&NXyS3%5f@%gKK5qHx^Wy5"

    config_file.write_profile(ini_file, "default", {"refresh_token": credential})

    assert config_file.read_profile(ini_file, "default", ["refresh_token"]) == {"refresh_token": credential}
    if os.name != "nt":
        assert stat.S_IMODE(ini_file.stat().st_mode) == 0o600


def test_write_profile_makes_the_profile_current_and_removes_none_values(tmp_path) -> None:
    ini_file = tmp_path / ".dhcore.ini"

    config_file.write_profile(ini_file, "default", {"access_token": "old", "client_id": "cli"})
    config_file.write_profile(ini_file, "default", {"access_token": None, "refresh_token": None})

    file = _read(ini_file)
    assert file["DEFAULT"]["current_environment"] == "default"
    assert dict(file["default"]) == {"current_environment": "default", "client_id": "cli"}


def test_write_profile_and_set_current_profile_write_securely(tmp_path) -> None:
    ini_file = tmp_path / ".dhcore.ini"

    config_file.write_profile(ini_file, "default", {"refresh_token": "token"})
    config_file.set_current_profile(ini_file, "other")

    file = _read(ini_file)
    assert file["DEFAULT"]["current_environment"] == "other"
    assert file["default"]["refresh_token"] == "token"
    if os.name != "nt":
        assert stat.S_IMODE(ini_file.stat().st_mode) == 0o600


def test_write_profile_preserves_existing_file_when_replace_fails(tmp_path, monkeypatch) -> None:
    ini_file = tmp_path / ".dhcore.ini"
    ini_file.write_text("[default]\nrefresh_token = old\n")

    def fail_replace(source: Path, target: Path) -> None:
        raise OSError("replace failed")

    monkeypatch.setattr(config_file.os, "replace", fail_replace)

    with pytest.raises(ClientError, match="Failed to write .dhcore.ini file: replace failed"):
        config_file.write_profile(ini_file, "default", {"refresh_token": "new"})

    assert ini_file.read_text() == "[default]\nrefresh_token = old\n"
    assert list(tmp_path.iterdir()) == [ini_file]


def test_read_profile_gives_none_for_missing_values_and_profiles(tmp_path) -> None:
    ini_file = tmp_path / ".dhcore.ini"
    ini_file.write_text("[default]\nclient_id = cli\n")

    assert config_file.read_profile(ini_file, "default", ["CLIENT_ID", "issuer"]) == {
        "CLIENT_ID": "cli",
        "issuer": None,
    }
    assert config_file.read_profile(ini_file, "other", ["client_id"]) == {"client_id": None}
    assert config_file.read_profile(tmp_path / "missing.ini", "default", ["client_id"]) == {"client_id": None}


def test_read_profile_wraps_invalid_config_as_client_error(tmp_path) -> None:
    ini_file = tmp_path / ".dhcore.ini"
    ini_file.write_text("invalid config line\n")

    with pytest.raises(ClientError, match="Failed to parse .dhcore.ini file"):
        config_file.read_profile(ini_file, "default", ["client_id"])


def test_current_profile_comes_from_dh_name_then_the_file_then_the_default(tmp_path, monkeypatch) -> None:
    ini_file = tmp_path / ".dhcore.ini"
    monkeypatch.delenv(config_file.PROFILE_VAR, raising=False)

    assert config_file.read_current_profile(ini_file) == config_file.DEFAULT_PROFILE
    ini_file.write_text("invalid config line\n")
    assert config_file.read_current_profile(ini_file) == config_file.DEFAULT_PROFILE
    ini_file.write_text("[DEFAULT]\ncurrent_environment = file\n")
    assert config_file.read_current_profile(ini_file) == "file"
    monkeypatch.setenv(config_file.PROFILE_VAR, "env")
    assert config_file.read_current_profile(ini_file) == "env"


def test_config_file_path_uses_configuration_var(monkeypatch, tmp_path) -> None:
    config_path = tmp_path / "custom.ini"
    monkeypatch.setenv(ConfigurationVars.DH_CONFIG.value, str(config_path))

    assert config_file.find_config_file() == config_path


@pytest.fixture
def config_dirs(monkeypatch, tmp_path):
    # Home, working directory, and a project folder holding the active venv.
    home, work, project = tmp_path / "home", tmp_path / "work", tmp_path / "project"
    for folder in (home, work, project):
        folder.mkdir()
    monkeypatch.delenv(ConfigurationVars.DH_CONFIG.value, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(work)
    monkeypatch.setattr(sys, "prefix", str(project / ".venv"))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "python"))
    return home, work, project


def test_config_file_path_prefers_the_working_directory(config_dirs) -> None:
    _, work, project = config_dirs
    (work / ".dhcore.ini").touch()
    (project / ".dhcore.ini").touch()

    assert config_file.find_config_file() == work / ".dhcore.ini"


def test_config_file_path_uses_the_folder_above_the_venv(config_dirs) -> None:
    _, _, project = config_dirs
    (project / ".dhcore.ini").touch()

    assert config_file.find_config_file() == project / ".dhcore.ini"


def test_config_file_path_falls_back_to_home_outside_a_venv(config_dirs, monkeypatch) -> None:
    home, _, project = config_dirs
    (project / ".dhcore.ini").touch()
    monkeypatch.setattr(sys, "base_prefix", sys.prefix)

    assert config_file.find_config_file() == home / ".dhcore.ini"


def test_config_file_path_from_configuration_var_wins_and_expands_home(config_dirs, monkeypatch) -> None:
    home, work, _ = config_dirs
    (work / ".dhcore.ini").touch()
    monkeypatch.setenv(ConfigurationVars.DH_CONFIG.value, "~/custom.ini")

    assert config_file.find_config_file() == home / "custom.ini"
