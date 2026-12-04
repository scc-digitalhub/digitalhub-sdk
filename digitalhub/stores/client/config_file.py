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

from digitalhub.stores.client.common.enums import ConfigurationVars
from digitalhub.utils.exceptions import ClientError
from digitalhub.utils.logger.logger import get_logger

logger = get_logger(__name__)

# Environment variable that selects the profile, over the file's current one.
PROFILE_VAR = "DH_NAME"

# Profile used when neither the environment nor the file selects one.
DEFAULT_PROFILE = "__default"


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


def read_current_profile(ini_file: Path) -> str:
    """Return the profile named by ``DH_NAME``, else the file's current one, else the default one."""
    profile = os.getenv(PROFILE_VAR)
    if profile is not None:
        return profile
    try:
        return _load(ini_file)["DEFAULT"].get("current_environment", DEFAULT_PROFILE)
    except ClientError:
        return DEFAULT_PROFILE


def read_profile(ini_file: Path, profile: str, names: list[str]) -> dict[str, str | None]:
    """Return the values of ``names`` in a profile of the file, None for the missing ones."""
    file = _load(ini_file)
    return {name: file.get(profile, name, fallback=None) for name in names}


def write_profile(ini_file: Path, profile: str, variables: dict) -> None:
    """Write the variables to a profile of the file and make it the current one; None removes a key."""
    file = _load(ini_file)
    if profile not in file.sections():
        file.add_section(profile)
    file["DEFAULT"]["current_environment"] = profile
    for key, value in variables.items():
        if value is None:
            file.remove_option(profile, key)
        else:
            file[profile][key] = str(value)
    _write(ini_file, file)


def set_current_profile(ini_file: Path, profile: str) -> None:
    """Make a profile the file's current one."""
    file = _load(ini_file)
    file["DEFAULT"]["current_environment"] = profile
    _write(ini_file, file)


def write_dotenv(dotenv_file: Path, variables: dict) -> None:
    """Write the variables, with upper-case keys, to a .env file, keeping its other keys; a failure is only logged."""
    values = {str(key).upper(): str(value) for key, value in variables.items() if value is not None}

    def write_values(temporary_path: Path) -> None:
        if dotenv_file.exists():
            with open(dotenv_file) as envfile, open(temporary_path, "w") as temporary_file:
                shutil.copyfileobj(envfile, temporary_file)
        for key, value in values.items():
            set_key(str(temporary_path), key, value, quote_mode="auto")

    try:
        _atomic_write(dotenv_file, write_values)
    except OSError:
        logger.debug("Failed to write credentials to .env file.")


def _load(ini_file: Path) -> ConfigParser:
    """Parse the credentials file; a missing file gives an empty one."""
    try:
        file = ConfigParser(interpolation=None)
        file.read(ini_file)
        return file
    except ConfigParserError as e:
        raise ClientError(f"Failed to parse .dhcore.ini file: {e}") from e


def _write(ini_file: Path, file: ConfigParser) -> None:
    """Write the credentials file atomically, readable only by the user."""

    def write_ini(temporary_path: Path) -> None:
        with open(temporary_path, "w") as inifile:
            file.write(inifile)

    try:
        _atomic_write(ini_file, write_ini)
    except OSError as e:
        raise ClientError(f"Failed to write .dhcore.ini file: {e}") from e


def _atomic_write(target_path: Path, write_fn: Callable[[Path], None]) -> None:
    """Write a temporary file next to the target with ``write_fn``, then replace the target with it."""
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
