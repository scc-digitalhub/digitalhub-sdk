# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

# Module import, resolved at call time: digitalhub.stores.session imports this
# package, so it may still be initializing when this module loads.
from digitalhub.stores import session as _session

if typing.TYPE_CHECKING:
    from digitalhub.stores.client.client import Client


def get_client() -> Client:
    """
    Return the user client of the session.
    """
    return _session.get_session().client()


def resolve_client(project: str | None = None) -> Client:
    """
    Return the client for a backend operation, resolved at the time of the operation.

    This is the single resolution point used by entities, contexts and processors. Callers
    must not keep the result: resolving on every use is what lets ``set_client_config()`` and
    future per-project credentials take effect everywhere. ``project`` is None for operations
    not scoped to a project, such as listing projects; today every project shares the default
    client, and the parameter is the hook for per-project credentials.
    """
    return _session.get_session().client(project)
