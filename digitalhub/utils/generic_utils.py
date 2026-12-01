# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import base64
import importlib.util as imputil
import json
import stat
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from warnings import warn
from zipfile import ZipFile

from slugify import slugify

from digitalhub.utils.io_utils import read_text


def get_timestamp() -> str:
    """
    Return the current time in ISO format, with the local timezone.
    """
    return datetime.now().astimezone().isoformat()


def decode_base64_string(string: str) -> str:
    """
    Decode a base64 string.
    """
    return base64.b64decode(string).decode()


def encode_string(string: str) -> str:
    """
    Encode a string in base64.
    """
    return base64.b64encode(string.encode()).decode()


def encode_source(path: str) -> str:
    """
    Read a file and encode its content in base64.
    """
    return encode_string(read_text(path))


def requests_chunk_download(
    source: str,
    filename: Path,
    timeout: float | tuple[float, float] = (10, 60),
) -> None:
    """
    Download a URL to a file in chunks. The default timeout is 10 seconds to connect and 60 to read.
    """
    import requests

    with requests.get(source, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        with filename.open("wb") as f:
            f.writelines(r.iter_content(chunk_size=8192))


def extract_archive(path: Path, filename: Path) -> None:
    """
    Extract a zip archive into a directory, refusing symbolic links and paths outside it.
    """
    base_dir = path.resolve()
    with ZipFile(filename, "r") as zip_file:
        members = zip_file.infolist()
        for member in members:
            if stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f"Unsafe symbolic link in archive: {member.filename}")

            target = (base_dir / member.filename).resolve()
            if not target.is_relative_to(base_dir):
                raise ValueError(f"Unsafe path in archive: {member.filename}")

        zip_file.extractall(base_dir, members=members)


@contextmanager
def create_archive(path: Path) -> Generator[Path, None, None]:
    """
    Zip a directory into a temporary archive that lives for the duration of the context.
    """
    with TemporaryDirectory() as temp_dir:
        filename = Path(temp_dir) / "archive.zip"
        with ZipFile(filename, "w") as zip_file:
            for file in path.rglob("*"):
                zip_file.write(file, file.relative_to(path))
        yield filename


class CustomJsonEncoder(json.JSONEncoder):
    """
    JSON encoder for dates, times and numpy values. Anything else becomes its string.
    """

    def default(self, obj: Any) -> Any:
        if isinstance(obj, (date, time)):
            return obj.isoformat()

        import numpy as np

        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return str(obj)


def dump_json(struct: Any) -> str:
    """
    Convert an object to a JSON string with CustomJsonEncoder.
    """
    return json.dumps(struct, cls=CustomJsonEncoder)


def slugify_string(filename: str, **kwargs) -> str:
    """
    Slugify a string, keeping lowercase letters, digits and dashes, up to 255 characters.
    """
    return slugify(filename, regex_pattern=r"[^-a-z0-9]+", max_length=255, **kwargs)


def import_function(path: Path, handler: str) -> Callable:
    """
    Import a function from a Python module file.
    """
    spec = imputil.spec_from_file_location(path.stem, path)
    if spec is None:
        raise RuntimeError(f"Error loading function source from {path!s}.")

    mod = imputil.module_from_spec(spec)
    if spec.loader is None:
        raise RuntimeError(f"Error getting module loader from {path!s}.")

    spec.loader.exec_module(mod)
    func = getattr(mod, handler)
    if not callable(func):
        raise TypeError(f"Handler '{handler}' is not a callable.")

    return func


def list_enum(enum: type[Enum]) -> list[Any]:
    """
    Return the values of an enum class.
    """
    return [member.value for member in enum]


def read_source(path: str) -> str:
    """
    Read a file and encode its content in base64, warning if it has Windows line endings.
    """
    text = read_text(path)
    if "\r\n" in text:
        warn("String contains a carriage return. It may not be parsed correctly from remote runtimes.")
    return encode_string(text)
