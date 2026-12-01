# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from mimetypes import guess_type
from pathlib import Path

from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.uri_utils import has_local_scheme

logger = get_logger(__name__)


def calculate_blob_hash(data_path: str) -> str:
    """
    Return the SHA-256 hash of a file, prefixed with 'sha256:'.
    """
    digest = sha256()
    with open(data_path, "rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def get_file_mime_type(data_path: str) -> str | None:
    """
    Return the MIME type guessed from the file name, or None.
    """
    return guess_type(data_path)[0]


def get_file_info_from_local(path: str, src_path: str) -> dict | None:
    """
    Return the info of the local file at path, recorded under src_path, or None if it cannot be read.
    """
    try:
        file_stat = Path(path).stat()
        return {
            "path": src_path,
            "name": Path(path).name,
            "content_type": get_file_mime_type(path),
            "size": file_stat.st_size,
            "hash": calculate_blob_hash(path),
            "last_modified": datetime.fromtimestamp(file_stat.st_mtime).astimezone().isoformat(),
        }
    except Exception:
        logger.debug(f"Failed to extract file info from local path '{path}'.", exc_info=True)
        return None


def get_file_info_from_s3(path: str, metadata: dict) -> dict | None:
    """
    Return the info of an S3 object from its metadata, or None if it cannot be read.
    """
    try:
        size = metadata["ContentLength"]
        # Below 20 MB an object is uploaded in one part, so its ETag is the MD5 of its content.
        hash_type = "md5" if size < 20 * 1024 * 1024 else "ETag"
        return {
            "path": path,
            "name": Path(path).name,
            "content_type": metadata["ContentType"],
            "size": size,
            "hash": f"{hash_type}:{metadata['ETag'][1:-1]}",
            "last_modified": metadata["LastModified"].isoformat(),
        }
    except Exception:
        logger.debug(f"Failed to extract file info from S3 path '{path}'.", exc_info=True)
        return None


def eval_zip_type(source: str) -> bool:
    """
    Return True if the source is a zip file.
    """
    return source.endswith(".zip") or get_file_mime_type(source) == "application/zip"


def eval_text_type(source: str) -> bool:
    """
    Return True if the source is a plain text file.
    """
    return get_file_mime_type(source) == "text/plain"


def eval_py_type(source: str) -> bool:
    """
    Return True if the source is a Python file.
    """
    return source.endswith(".py") or get_file_mime_type(source) == "text/x-python"


def eval_local_source(source: str | list[str]) -> None:
    """
    Raise ValueError unless the source is a local path or a non-empty list of local files.
    """
    if isinstance(source, list):
        if not source:
            raise ValueError("Empty list of sources.")
        source_is_local = all(has_local_scheme(s) for s in source)
        for s in source:
            if Path(s).is_dir():
                raise ValueError(f"Invalid source path: {s}. List of paths must be list of files, not directories.")
    else:
        source_is_local = has_local_scheme(source)

    if not source_is_local:
        raise ValueError("Invalid source path. Source must be a local path.")


def eval_zip_sources(source: str | list[str]) -> bool:
    """
    Return True if the source is a single zip file.
    """
    if isinstance(source, list):
        if len(source) > 1:
            return False
        source = source[0]
    elif Path(source).is_dir():
        return False
    return eval_zip_type(source)
