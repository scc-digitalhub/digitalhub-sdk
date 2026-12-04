# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
import typing
from collections.abc import Mapping
from contextvars import ContextVar
from types import MappingProxyType

from digitalhub.entities._commons.enums import EntityTypes, Relationship
from digitalhub.factory.entity import entity_factory
from digitalhub.runtimes.enums import RuntimeEnvVar
from digitalhub.stores.client.common.enums import ApiType, BackendOp
from digitalhub.stores.client.compiler.operation import ClientOp
from digitalhub.stores.client.compiler.targets import BaseEntityTarget, ContextEntityTarget
from digitalhub.stores.client.factory import resolve_client
from digitalhub.stores.session import RunState
from digitalhub.utils.exceptions import BackendError, ContextError, EntityNotExistsError
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from pathlib import Path

    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities.run._base.entity import Run
    from digitalhub.stores.client.client import Client
    from digitalhub.stores.session import ProjectData, ProjectSession

logger = get_logger(__name__)


# Run state local to the current execution context, by project name. One
# module-level variable instead of one per Context: contextvars.Context objects
# keep strong references to their variables. The mapping is replaced, never
# mutated, because copied execution contexts share it.
_LOCAL_RUN_STATE: ContextVar[Mapping[str, RunState]] = ContextVar(
    "digitalhub_local_run_state",
    default=MappingProxyType({}),
)


class Context:
    """
    Context of a project: a view on its project session, with the run of the current execution.

    Creating one calls nobody. ``client`` is resolved on every access; ``config``
    and ``root`` read the project from Core the first time one is needed. ``run``
    is the active run of the execution context or, as a fallback, the run of the
    container.
    """

    def __init__(self, project: ProjectSession) -> None:
        self.name: str = project.name
        self._project = project

    @property
    def client(self) -> Client:
        """Resolve the project's client now."""
        return resolve_client(self.name)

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
            obj = self.client.execute(
                ClientOp(
                    category=ApiType.BASE,
                    operation=BackendOp.READ,
                    target=BaseEntityTarget(EntityTypes.PROJECT.value, self.name),
                )
            )
        except EntityNotExistsError:
            raise ContextError(f"Project '{self.name}' not found.")
        # The project entity imports this module through its processor: the class is only promised.
        project = entity_factory.build_entity_from_dict(obj)
        return self._project.remember(project.spec.config, project.spec.source)  # ty: ignore[missing-attribute]

    @property
    def is_running(self) -> bool:
        return self.run is not None

    @property
    def run(self) -> Run | None:
        self._search_run_ctx()
        return self._get_run_context_state().run

    @property
    def logged(self) -> dict[str, str]:
        return self._get_run_context_state().logged

    def _get_local_state(self) -> RunState | None:
        return _LOCAL_RUN_STATE.get().get(self.name)

    def _set_local_state(self, state: RunState | None) -> None:
        states = dict(_LOCAL_RUN_STATE.get())
        if state is None:
            states.pop(self.name, None)
        else:
            states[self.name] = state
        _LOCAL_RUN_STATE.set(MappingProxyType(states))

    def _get_run_context_state(self) -> RunState:
        state = self._get_local_state()
        return state if state is not None else self._project.fallback_run

    def _search_run_ctx(self) -> None:
        """
        Search for the run whose id is in the environment, unless a run was set here or the search ended.

        The search ends when the run is found or does not exist. After any
        other error it is repeated at the next access, so a transient backend
        error does not lose the run, and the produced_by relationships, for
        the whole process.
        """
        project = self._project
        if self._get_local_state() is not None or project.fallback_searched:
            return
        with project.fallback_lock:
            if project.fallback_searched:
                return

            run_id = os.getenv(RuntimeEnvVar.RUN_ID.value)
            if run_id is not None:
                try:
                    run = self._get_run(run_id)
                except EntityNotExistsError:
                    logger.debug(f"Run '{run_id}' set in environment but not found in backend.")
                except BackendError:
                    logger.debug(f"Run '{run_id}' set in environment could not be read; retrying later.", exc_info=True)
                    return
                else:
                    project.fallback_run = project.fallback_run._replace(run=run)
            project.fallback_searched = True

    def set_run(self, run: Run) -> None:
        """
        Set the current run.
        """
        self._project.fallback_searched = True
        self._set_local_state(RunState(run, {}))

    def unset_run(self) -> None:
        """
        Clear the current run and its logged items.
        """
        self._project.fallback_searched = True
        state = self._get_local_state()
        if state is not None:
            state.logged.clear()
        self._set_local_state(None)

    def register_entity(self, obj: ContextEntity) -> ContextEntity:
        """
        Add a logged item to the context. Sets the PRODUCEDBY
        relationship from the current run.
        """
        run = self.run
        if run is None:
            raise ContextError("Cannot register entity without an active run.")

        obj.add_relationship(Relationship.PRODUCEDBY.value, f"{run.key}:{run.id}")
        self.logged[obj.name] = obj.key
        return obj

    def _get_run(self, run_id: str) -> Run:
        """
        Read a run of the project from the backend.
        """
        run_dict = self.client.execute(
            ClientOp(
                category=ApiType.CONTEXT,
                operation=BackendOp.READ,
                target=ContextEntityTarget(self.name, EntityTypes.RUN.value, run_id),
            )
        )
        # The run entity imports this module through ContextEntity: the class is only promised.
        return entity_factory.build_entity_from_dict(obj=run_dict, entity_type=EntityTypes.RUN.value)  # ty: ignore[invalid-explicit-return]
