# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
import shutil
import warnings
from base64 import b64encode
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlparse, urlunparse

if TYPE_CHECKING:
    from git import Repo


class GitCredentialsType(Enum):
    """
    Environment variables that hold the git credentials.
    """

    USERNAME = "GIT_USERNAME"
    PASSWORD = "GIT_PASSWORD"
    TOKEN = "GIT_TOKEN"


def clone_repository(path: Path, url: str) -> None:
    """
    Clone a repository into path, replacing its content, and check out the ref in the URL fragment.
    """
    shutil.rmtree(path, ignore_errors=True)
    repo = clone_from_url(url, path)
    checkout_object = urlparse(url).fragment
    if checkout_object:
        repo.git.checkout(checkout_object)


def get_git_username_password_from_token(token: str) -> tuple[str, str]:
    """
    Return the username and password that authenticate with a token.

    GitHub and GitLab personal access tokens use "oauth2" as the username;
    any other token is the username, with "x-oauth-basic" as the password.
    """
    if token.startswith(("github_pat_", "glpat_", "glpat-", "ghp_", "gloas-")):
        return "oauth2", token
    return token, "x-oauth-basic"


def _clean_git_remote_url(url: str) -> str:
    url_obj = urlparse(url)
    netloc = url_obj.netloc.rsplit("@", maxsplit=1)[-1]
    return urlunparse((url_obj.scheme, netloc, url_obj.path, "", "", ""))


def _git_auth_environment() -> dict[str, str] | None:
    username = os.getenv(GitCredentialsType.USERNAME.value)
    password = os.getenv(GitCredentialsType.PASSWORD.value)
    token = os.getenv(GitCredentialsType.TOKEN.value)

    if token is not None:
        username, password = get_git_username_password_from_token(token)

    if username is None or password is None:
        return None

    try:
        config_count = int(os.getenv("GIT_CONFIG_COUNT", "0"))
    except ValueError as e:
        raise ValueError("GIT_CONFIG_COUNT must be an integer.") from e
    if config_count < 0:
        raise ValueError("GIT_CONFIG_COUNT cannot be negative.")

    credentials = b64encode(f"{username}:{password}".encode()).decode("ascii")
    return {
        "GIT_CONFIG_COUNT": str(config_count + 1),
        f"GIT_CONFIG_KEY_{config_count}": "http.extraHeader",
        f"GIT_CONFIG_VALUE_{config_count}": f"Authorization: Basic {credentials}",
    }


def clone_from_url(url: str, path: Path) -> Repo:
    """
    Clone a repository over HTTP(S), passing the credentials as a header instead of in the URL.
    """
    try:
        from git import Repo
    except ImportError as e:
        if "Bad git executable." in str(e):
            warnings.warn("git is not installed. Please install git and try again.", RuntimeWarning)
        raise

    return Repo.clone_from(
        url=_clean_git_remote_url(url),
        to_path=path,
        env=_git_auth_environment(),
    )
