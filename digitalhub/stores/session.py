# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import threading
import typing
from pathlib import Path
from typing import NamedTuple

from digitalhub.stores.client.client import Client
from digitalhub.stores.client.http import HttpTransport
from digitalhub.stores.client.identity import Identity
from digitalhub.stores.data.builder import StoreBuilder

if typing.TYPE_CHECKING:
    from digitalhub.entities.run._base.entity import Run
    from digitalhub.stores.data._base.credentials import StoreCredentials
    from digitalhub.stores.data._base.store import Store


class ProjectData(NamedTuple):
    """What the SDK keeps of a project read from Core."""

    config: dict
    root: Path


class RunState(NamedTuple):
    """A run and the entities registered while it runs."""

    run: Run | None
    logged: dict[str, str]


class ProjectSession:
    """
    Session of one project, created from its name without calling Core.

    It keeps what the process learned about the project: its data, read
    from Core when first needed, and the run named by ``RUN_ID``, searched
    once. The process session drops it when the profile changes, so both are
    read again from the new Core.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self.data: ProjectData | None = None
        self.fallback_run = RunState(None, {})
        self.fallback_searched = False
        self.fallback_lock = threading.Lock()

    def remember(self, config: dict, source: str) -> ProjectData:
        """Keep the data of the project as Core returned it, and return it."""
        self.data = ProjectData(config, Path(source))
        return self.data


class Session:
    """
    Owner of the connection pool, user identity, project sessions and stores.

    The SDK uses one per process, returned by ``get_session()``. ``transport`` defaults
    to a new pool owned by the session; ``identity`` defaults to the profile and
    environment credentials, loaded on first use. Tests pass ``transport`` and ``identity``.
    """

    def __init__(
        self,
        *,
        transport: HttpTransport | None = None,
        identity: Identity | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._transport = transport if transport is not None else HttpTransport()
        self._identity = identity
        self._user_client: Client | None = None
        self._projects: dict[str, ProjectSession] = {}
        self._stores: StoreBuilder | None = None

    def set_current_profile(self, profile: str) -> None:
        """
        Switch the user identity to another profile and drop the project sessions.
        """
        with self._lock:
            self.identity().set_current_profile(profile)
            self._projects = {}

    def identity(self) -> Identity:
        """
        Return the user identity, loaded on first use.
        """
        with self._lock:
            if self._identity is None:
                self._identity = Identity(self._transport)
            return self._identity

    def client(self, project: str | None = None) -> Client:
        """
        Return the client for an operation.
        """
        with self._lock:
            if self._user_client is None:
                self._user_client = Client(self._transport, self.identity())
            return self._user_client

    def project(self, name: str) -> ProjectSession:
        """
        Return the session of a project, creating it on first use.
        """
        with self._lock:
            project = self._projects.get(name)
            if project is None:
                project = ProjectSession(name)
                self._projects[name] = project
            return project

    def forget_project(self, name: str) -> None:
        """
        Drop the session of a project.
        """
        with self._lock:
            self._projects.pop(name, None)

    def store(self, uri: str, project: str | None = None) -> Store:
        """
        Return the store for a URI.
        """
        with self._lock:
            if self._stores is None:
                self._stores = StoreBuilder(self.store_credentials())
            stores = self._stores
        return stores.get(uri)

    def store_credentials(self, project: str | None = None) -> StoreCredentials:
        """
        Return the credentials stores connect with.
        """
        return _UserStoreCredentials(self)


class _UserStoreCredentials:
    """Store credentials read from the session's user identity on every use."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> dict:
        return self._session.identity().get_credentials_and_config()

    def refresh(self) -> bool:
        return self._session.identity().refresh(check_token_validity=True)


_session: Session | None = None
_session_lock = threading.Lock()


def get_session() -> Session:
    """
    Return the process session, creating it on first use.
    """
    global _session
    session = _session
    if session is None:
        with _session_lock:
            if _session is None:
                _session = Session()
            session = _session
    return session
