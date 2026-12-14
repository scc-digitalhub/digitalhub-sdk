# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._base.context.entity import ContextEntity
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._commons.keys import EntityRef
from digitalhub.entities._mixin.unversioned.mixin import UnversionedMixin
from digitalhub.entities.task._base.processor import TaskProcessor

if typing.TYPE_CHECKING:
    from digitalhub.entities.run._base.entity import Run


class Task(ContextEntity, UnversionedMixin):
    """
    A class representing a task.
    """

    ENTITY_TYPE = EntityTypes.TASK.value

    def __init__(
        self,
        project: str,
        uuid: str,
        kind: str,
        metadata,
        spec,
        status,
        user: str | None = None,
    ) -> None:
        super().__init__(project, kind, metadata, spec, status, user)
        self._init_unversioned_identity(project, uuid, kind)

    ##############################
    #  Task methods
    ##############################

    def run(
        self,
        run_kind: str,
        save: bool = True,
        **kwargs,
    ) -> Run:
        """
        Create a run of the task, without executing it.

        ``run.run()`` executes the run, after ``run.build()`` for a local run.
        ``function.run()`` and ``workflow.run()`` create the run and execute it
        in one call.

        Parameters
        ----------
        run_kind : str
            Kind of the run.
        save : bool
            Whether to save the run in Core; otherwise it is only built locally.
        **kwargs : dict
            Fields of the run, such as ``local_execution`` or the run parameters.

        Returns
        -------
        Run
            The new run.
        """
        return TaskProcessor().build_run(self, run_kind, save=save, **kwargs)

    def _get_task_string(self) -> str:
        """
        Get task string.
        """
        return str(EntityRef(self.kind, self.project, id=self.id))
