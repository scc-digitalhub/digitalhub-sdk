# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import re
from enum import Enum
from urllib.parse import unquote, urlparse


class SchemeCategory(Enum):
    """
    URI scheme categories.
    """

    S3 = "s3"
    HF = "hf"
    LOCAL = "local"
    REMOTE = "remote"
    SQL = "sql"
    GIT = "git"


_SCHEME_CATEGORIES = {
    "": SchemeCategory.LOCAL,
    "http": SchemeCategory.REMOTE,
    "https": SchemeCategory.REMOTE,
    "zip+http": SchemeCategory.REMOTE,
    "zip+https": SchemeCategory.REMOTE,
    "hf": SchemeCategory.HF,
    "huggingface": SchemeCategory.HF,
    "s3": SchemeCategory.S3,
    "s3a": SchemeCategory.S3,
    "s3n": SchemeCategory.S3,
    "zip+s3": SchemeCategory.S3,
    "sql": SchemeCategory.SQL,
    "postgresql": SchemeCategory.SQL,
    "git": SchemeCategory.GIT,
    "git+http": SchemeCategory.GIT,
    "git+https": SchemeCategory.GIT,
}


def map_uri_scheme(uri: str) -> str:
    """
    Map a URI to its scheme category, e.g. 'local', 'remote', 's3', 'sql' or 'git'.
    """
    # Windows paths (C:\path, C:/path or \\network\share) are local.
    if re.match(r"^[a-zA-Z]:[\\/]", uri) or uri.startswith(r"\\"):
        return SchemeCategory.LOCAL.value

    scheme = urlparse(uri).scheme
    if scheme in ("file", "local"):
        raise ValueError("For local URI, do not use any scheme.")
    category = _SCHEME_CATEGORIES.get(scheme)
    if category is None:
        raise ValueError(f"Unknown scheme '{scheme}'!")
    return category.value


def parse_sql_path(path: str) -> dict:
    """
    Parse ``sql://<database>/<schema>/<table>``, or ``sql://<database>/<table>`` with schema ``public``,
    into its ``database``, ``schema`` and ``table``.
    """
    err_msg = (
        "Invalid SQL path. Must use sql:// or postgresql:// with <database>/<schema>/<table> or <database>/<table>"
    )
    protocol, pth = path.split("://")
    components = pth.split("/")
    if protocol not in ("sql", "postgresql") or not (2 <= len(components) <= 3):
        raise ValueError(err_msg)
    database = components[0]
    table = components[-1]
    schema = components[1] if len(components) == 3 else "public"
    return {"database": database, "schema": schema, "table": table}


def has_local_scheme(uri: str) -> bool:
    """
    Return True if the URI is a local path.
    """
    return map_uri_scheme(uri) == SchemeCategory.LOCAL.value


def has_remote_scheme(uri: str) -> bool:
    """
    Return True if the URI has an HTTP(S) scheme.
    """
    return map_uri_scheme(uri) == SchemeCategory.REMOTE.value


def has_hf_scheme(uri: str) -> bool:
    """
    Return True if the URI has a Hugging Face scheme.
    """
    return map_uri_scheme(uri) == SchemeCategory.HF.value


def has_s3_scheme(uri: str) -> bool:
    """
    Return True if the URI has an S3 scheme.
    """
    return map_uri_scheme(uri) == SchemeCategory.S3.value


def has_sql_scheme(uri: str) -> bool:
    """
    Return True if the URI has an SQL scheme.
    """
    return map_uri_scheme(uri) == SchemeCategory.SQL.value


def has_git_scheme(uri: str) -> bool:
    """
    Return True if the URI has a git scheme.
    """
    return map_uri_scheme(uri) == SchemeCategory.GIT.value


def has_zip_scheme(uri: str) -> bool:
    """
    Return True if the URI has a zip scheme.
    """
    return uri.startswith("zip+")


def get_filename_from_uri(uri: str) -> str:
    """
    Return the last part of the URI path.
    """
    path = unquote(urlparse(uri).path).replace("\\", "/").rstrip("/")
    return path.split("/")[-1]
