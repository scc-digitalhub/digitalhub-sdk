# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.stores.client.factory import get_client
from digitalhub.stores.session import get_session


def refresh_token() -> None:
    """
    Refresh the current access token.

    Uses the OAuth2 refresh token, or exchanges the personal access token,
    stored in the client configuration to obtain a new access token.
    """
    get_client().eval_retry()


def get_credentials_and_config() -> dict:
    """
    Get current client credentials and configuration.

    Returns
    -------
    dict
        Current client credentials and configuration details.
    """
    return get_client().get_credentials_and_config()


def set_current_profile(profile: str) -> None:
    """
    Set the current credentials profile.

    What the SDK read about projects with the previous profile, such as
    their default store, is dropped and read again when needed.

    Parameters
    ----------
    profile : str
        Name of the credentials profile to set.
    """
    get_session().set_current_profile(profile)


def get_current_profile() -> str:
    """
    Get the name of the current credentials profile.

    Returns
    -------
    str
        Name of the current credentials profile.
    """
    return get_client().get_current_profile()


def get_k8s_resource_profiles() -> list[str]:
    """
    Get the Kubernetes resource profiles that Core publishes in its well-known configuration.

    Returns
    -------
    list[str]
        Kubernetes resource profile names.
    """
    return get_client().get_k8s_resource_profiles()
