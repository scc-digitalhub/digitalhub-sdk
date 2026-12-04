# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable
from configparser import ConfigParser
from configparser import Error as ConfigParserError
from pathlib import Path
from tempfile import NamedTemporaryFile

from dotenv import set_key

from digitalhub.stores.client.common.enums import ConfigurationVars, SetCreds
from digitalhub.utils.exceptions import ClientError


def find_config_file() -> Path:
    """
    Return the credentials file: ``DH_CONFIG``, else the first existing ``.dhcore.ini``
    in the working directory or above the active virtual environment, else ``~/.dhcore.ini``.
    """
    if dh_config := os.getenv(ConfigurationVars.DH_CONFIG.value):
        return Path(dh_config).expanduser().resolve()

    candidates = [Path.cwd() / ".dhcore.ini"]
    if sys.prefix != sys.base_prefix:
        candidates.append(Path(sys.prefix).parent / ".dhcore.ini")
    for path in candidates:
        if path.is_file():
            return path

    return Path.home() / ".dhcore.ini"


def _atomic_write_text_secure(target_path: Path, write_fn: Callable[[Path], None]) -> None:
    with NamedTemporaryFile(mode="w", dir=target_path.parent, delete=False) as temporary_file:
        temporary_path = Path(temporary_file.name)
    try:
        write_fn(temporary_path)
        try:
            os.chmod(temporary_path, 0o600)
        except OSError:
            if os.name != "nt":
                raise
        with open(temporary_path, "rb+") as temporary_file:
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, target_path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def write_dotenv(variables: dict, dotenv_file: Path) -> None:
    """
    Write the variables, with upper-case keys, to the .env file, keeping its other keys.
    """
    current_values = {str(key).upper(): str(value) for key, value in variables.items() if value is not None}

    def write_values(temporary_path: Path) -> None:
        if dotenv_file.exists():
            with open(dotenv_file) as envfile, open(temporary_path, "w") as temporary_file:
                shutil.copyfileobj(envfile, temporary_file)

        for key, value in current_values.items():
            set_key(str(temporary_path), key, value, quote_mode="auto")

    _atomic_write_text_secure(dotenv_file, write_values)


def load_file(ini_file: Path) -> ConfigParser:
    """
    Load the credentials configuration from the .dhcore.ini file.
    """
    try:
        file = ConfigParser(interpolation=None)
        file.read(ini_file)
        return file
    except ConfigParserError as e:
        raise ClientError(f"Failed to parse .dhcore.ini file: {e}") from e


def load_profile(file: ConfigParser) -> str:
    """
    Load the current credentials profile name from the .dhcore.ini file.
    """
    return file["DEFAULT"].get("current_environment", SetCreds.DEFAULT.value)


def write_file(variables: dict, profile: str, ini_file: Path) -> None:
    """
    Write the variables to a profile of the .dhcore.ini file and make it the current one; None removes a key.
    """
    try:
        cfg = load_file(ini_file)

        sections = cfg.sections()
        if profile not in sections:
            cfg.add_section(profile)

        cfg["DEFAULT"]["current_environment"] = profile
        for k, v in variables.items():
            if v is None:
                cfg.remove_option(profile, k)
            else:
                cfg[profile][k] = str(v)

        def write_profile(temporary_path: Path) -> None:
            with open(temporary_path, "w") as inifile:
                cfg.write(inifile)

        _atomic_write_text_secure(ini_file, write_profile)

    except OSError as e:
        raise ClientError(f"Failed to write .dhcore.ini file: {e}")


def set_current_profile(environment: str, ini_file: Path) -> None:
    """
    Set the current credentials profile in the .dhcore.ini file.
    """
    try:
        cfg = load_file(ini_file)
        cfg["DEFAULT"]["current_environment"] = environment

        def write_profile(temporary_path: Path) -> None:
            with open(temporary_path, "w") as inifile:
                cfg.write(inifile)

        _atomic_write_text_secure(ini_file, write_profile)

    except OSError as e:
        raise ClientError(f"Failed to write .dhcore.ini file: {e}")
