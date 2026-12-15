# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._commons.enums import EntityTypes, Relationship
from digitalhub.entities._commons.keys import EntityKey, EntityRef
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.factory.entity import entity_factory

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.protocol import ContextEntityProtocol
    from digitalhub.entities.run._base.entity import Run
    from digitalhub.entities.task._base.entity import Task


class TaskProcessor:
    """Build the runs of a task."""

    def __init__(self, crud_processor: ContextEntityCRUDProcessor | None = None) -> None:
        self.crud_processor = ContextEntityCRUDProcessor() if crud_processor is None else crud_processor

    def build_run(
        self,
        task: Task,
        run_kind: str,
        save: bool = True,
        executable: ContextEntityProtocol | None = None,
        **kwargs,
    ) -> Run:
        """Build a run from a task, related to its executable; a local run gets the spec Core builds only for remote runs."""
        exec_kind = entity_factory.get_executable_kind(task.kind)
        exec_type = entity_factory.get_entity_type_from_kind(exec_kind)
        kwargs[exec_type] = getattr(task.spec, exec_type)
        params = {
            **kwargs,
            "project": task.project,
            "task": task._get_task_string(),
            "kind": run_kind,
            "entity_type": EntityTypes.RUN.value,
        }
        run = typing.cast("Run", self.crud_processor.build_context_entity_from_params(**params))
        ref = EntityRef.parse(kwargs[exec_type])
        executable_key = str(EntityKey(ref.project, exec_type, ref.kind, ref.name, ref.id))
        run.add_relationship(Relationship.RUN_OF.value, executable_key)
        if run.local_execution():
            if executable is None:
                executable = self.crud_processor.read_context_entity(executable_key)
            spec = {**task.spec.to_dict(), **run.spec.to_dict(), **executable.spec.to_dict()}
            run.spec = run.spec.from_dict(spec)
        if save:
            self.crud_processor.create_context_entity(run)
        return run
