# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import threading
import typing
from pathlib import Path

from digitalhub.context.context import Context
from digitalhub.utils.exceptions import ContextError

if typing.TYPE_CHECKING:
    from digitalhub.entities.project._base.entity import Project


class ContextBuilder:
    """
    The project contexts of a session, by project name.

    The session owns one; see ``digitalhub.stores.session``. Concurrent builds
    of the same project return the same context.
    """

    def __init__(self) -> None:
        self._instances: dict[str, Context] = {}
        self._lock = threading.Lock()

    def build(self, project: Project) -> Context:
        """
        Create the context of a project, or update the existing one, and return it.
        """
        with self._lock:
            context = self._instances.get(project.name)
            if context is None:
                context = Context(project)
                self._instances[project.name] = context
            else:
                context.config = project.spec.config
                context.root = Path(project.spec.source)
            return context

    def get(self, project: str) -> Context:
        """
        Retrieve a context instance by project name.
        """
        with self._lock:
            context = self._instances.get(project)
        if context is None:
            raise ContextError(f"Context '{project}' not found. Get or create a project named '{project}'.")
        return context

    def remove(self, project: str) -> None:
        """
        Remove a project's context from the registry.
        """
        with self._lock:
            self._instances.pop(project, None)
