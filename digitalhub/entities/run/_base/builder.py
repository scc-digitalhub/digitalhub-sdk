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
from digitalhub.entities.run._base.entity import Run


class RunBuilder(UnversionedBuilder[Run], RuntimeEntityBuilder):
    """
    Run builder.
    """

    ENTITY_TYPE = EntityTypes.RUN.value

    def build(
        self,
        project: str,
        kind: str,
        name: str | None = None,
        uuid: str | None = None,
        extensions: list[dict] | None = None,
        labels: list[str] | None = None,
        task: str | None = None,
        **kwargs,
    ) -> Run:
        """
        Create a new object.
        """
        if self.VALIDATE_RUNTIME_ATTRIBUTES:
            if task is None:
                raise EntityError("Missing task in run spec")
            self._check_kind_validity(task)

        uuid = build_uuid(uuid)
        metadata = build_metadata(
            project=project,
            name=name,
            labels=labels,
        )
        if name is None:
            name = metadata.name
        spec = self.build_spec(task=task, **kwargs)
        status = self.build_status()
        run = self.build_entity(
            project=project,
            name=name,
            uuid=uuid,
            kind=kind,
            metadata=metadata,
            spec=spec,
            status=status,
        )
        run._extend_extensions(extensions or [])
        return run

    def _check_kind_validity(self, task: str) -> None:
        """
        Check kind validity.
        """
        task_kind = EntityRef.parse(task).kind
        if task_kind not in self.get_all_kinds():
            raise EntityError(f"Invalid run '{self.ENTITY_KIND}' for task kind '{task_kind}'")

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the name, taken from the metadata when missing, and the
        extensions to the unversioned fields.
        """
        name = obj.get("name")
        if name is None:
            name = obj.get("metadata", {}).get("name")
        return {**super()._parse_dict(obj), "name": name, "extensions": obj.get("extensions", [])}
