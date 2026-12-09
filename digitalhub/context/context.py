# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
import typing
from contextvars import ContextVar

from digitalhub.entities._commons.enums import EntityTypes, Relationship
from digitalhub.factory.entity import entity_factory
from digitalhub.runtimes.enums import RuntimeEnvVar
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import base_path, context_path
from digitalhub.stores.session import RunState
from digitalhub.utils.exceptions import BackendError, ContextError, EntityNotExistsError
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from pathlib import Path

    from digitalhub.entities._base.context.protocol import ContextEntityProtocol
    from digitalhub.entities.run._base.entity import Run
    from digitalhub.stores.session import ProjectData, ProjectSession

logger = get_logger(__name__)


# Runs executing in the current execution context, by project name. One
# module-level variable instead of one per Context: contextvars.Context objects
# keep strong references to their variables. The dict is replaced, never
# mutated, because copied execution contexts share it.
_LOCAL_RUNS: ContextVar[dict[str, RunState]] = ContextVar("digitalhub_local_runs")


class Context:
    """
    Context of a project: a view on its project session, with the run of the current execution.

    Creating one calls nobody. ``config`` and ``root`` read the project from Core
    the first time one is needed. ``run`` is the run executing in the execution
    context or, as a fallback, the run of the container.
    """

    def __init__(self, project: ProjectSession) -> None:
        self.name: str = project.name
        self._project = project

    @property
    def config(self) -> dict:
        return self._data().config

    @property
    def root(self) -> Path:
        return self._data().root

    def ensure_root(self) -> Path:
        """Create and return the local context root."""
        root = self.root
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _data(self) -> ProjectData:
        """Return the project data, reading the project from Core the first time."""
        data = self._project.data
        if data is not None:
            return data
        try:
            obj = resolve_client(self.name).get(base_path(EntityTypes.PROJECT.value, self.name))
        except EntityNotExistsError:
            raise ContextError(f"Project '{self.name}' not found.")
        # The project entity imports this module through its processor: the class is only promised.
        project = entity_factory.build_entity_from_dict(obj)
        return self._project.remember(project.spec.config, project.spec.source)  # ty: ignore[missing-attribute]

    @property
    def run(self) -> Run | None:
        return self._state().run

    @property
    def logged(self) -> dict[str, str]:
        return self._state().logged

    def _state(self) -> RunState:
        """
        Return the state of the run executing here or, failing that, of the run whose id is in the environment.

        The run of the environment is searched once. The search ends when the
        run is found or does not exist. After any other error it is repeated at
        the next access, so a transient backend error does not lose the run,
        and the produced_by relationships, for the whole process.
        """
        state = _LOCAL_RUNS.get({}).get(self.name)
        if state is not None:
            return state
        project = self._project
        with project.fallback_lock:
            if project.fallback_run is not None:
                return project.fallback_run
            run_id = os.getenv(RuntimeEnvVar.RUN_ID.value)
            run = None
            if run_id is not None:
                try:
                    run = self._get_run(run_id)
                except EntityNotExistsError:
                    logger.debug(f"Run '{run_id}' set in environment but not found in backend.")
                except BackendError:
                    logger.debug(f"Run '{run_id}' set in environment could not be read; retrying later.", exc_info=True)
                    return RunState(None, {})
            project.fallback_run = RunState(run, {})
            return project.fallback_run

    def set_run(self, run: Run) -> None:
        """
        Set the run executing in this execution context.
        """
        _LOCAL_RUNS.set({**_LOCAL_RUNS.get({}), self.name: RunState(run, {})})

    def unset_run(self) -> None:
        """
        Clear the run executing in this execution context, and its logged items.
        """
        runs = dict(_LOCAL_RUNS.get({}))
        state = runs.pop(self.name, None)
        if state is not None:
            state.logged.clear()
        _LOCAL_RUNS.set(runs)

    def register_entity(self, obj: ContextEntityProtocol) -> None:
        """
        Add a logged item to the current run, with the PRODUCEDBY relationship. Without a run, do nothing.
        """
        state = self._state()
        if state.run is None:
            return
        obj.add_relationship(Relationship.PRODUCEDBY.value, f"{state.run.key}:{state.run.id}")
        state.logged[obj.name] = obj.key

    def _get_run(self, run_id: str) -> Run:
        """
        Read a run of the project from the backend.
        """
        run_dict = resolve_client(self.name).get(context_path(self.name, EntityTypes.RUN.value, run_id))
        # The run entity imports this module through ContextEntity: the class is only promised.
        return entity_factory.build_entity_from_dict(obj=run_dict, entity_type=EntityTypes.RUN.value)  # ty: ignore[invalid-explicit-return]
