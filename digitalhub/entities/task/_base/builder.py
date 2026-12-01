# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._commons.keys import EntityRef
from digitalhub.entities._constructors.metadata import build_metadata
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._mixin.runtime_entity.builder import EntityError, RuntimeEntityBuilder
from digitalhub.entities._mixin.unversioned.builder import UnversionedBuilder
from digitalhub.entities.task._base.entity import Task


class TaskBuilder(UnversionedBuilder[Task], RuntimeEntityBuilder):
    """
    Task builder.
    """

    ENTITY_TYPE = EntityTypes.TASK.value

    def build(
        self,
        project: str,
        kind: str,
        name: str | None = None,
        uuid: str | None = None,
        labels: list[str] | None = None,
        **kwargs,
    ) -> Task:
        """
        Create a new object.
        """
        if self.VALIDATE_RUNTIME_ATTRIBUTES:
            fnc = kwargs.get("function", None)
            wkf = kwargs.get("workflow", None)
            executable = fnc if fnc is not None else wkf
            if executable is None:
                raise EntityError("Function or workflow must be provided")
            self._check_kind_validity(executable)

        uuid = build_uuid(uuid)
        metadata = build_metadata(
            project=project,
            name=name,
            labels=labels,
        )
        spec = self.build_spec(
            **kwargs,
        )
        status = self.build_status()
        return self.build_entity(
            project=project,
            uuid=uuid,
            kind=kind,
            metadata=metadata,
            spec=spec,
            status=status,
        )

    def _check_kind_validity(self, executable: str) -> None:
        """
        Check kind validity.
        """
        exec_kind = EntityRef.parse(executable).kind
        if self.EXECUTABLE_KIND != exec_kind:
            raise EntityError(f"Invalid task '{self.ENTITY_KIND}' for executable kind '{exec_kind}'")
