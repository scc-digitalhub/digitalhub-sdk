# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.entity.builder import EntityBuilder
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes
from digitalhub.entities._constructors.metadata import build_metadata
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities.log._base.entity import Log
from digitalhub.entities.log._base.spec import LogSpec


class LogLogBuilder(EntityBuilder[Log]):
    """
    LogLogBuilder builder.
    """

    ENTITY_TYPE = EntityTypes.LOG.value
    ENTITY_CLASS = Log
    ENTITY_SPEC_CLASS = LogSpec
    ENTITY_STATUS_CLASS = Status
    ENTITY_KIND = EntityKinds.LOG_LOG.value

    def build(
        self,
        project: str,
        kind: str,
        uuid: str,
        run: str,
        description: str | None = None,
        labels: list[str] | None = None,
        extensions: list | None = None,
        **kwargs,
    ) -> Log:
        """
        Create a new object.
        """
        uuid = build_uuid(uuid)
        metadata = build_metadata(
            project=project,
            description=description,
            labels=labels,
        )
        spec = self.build_spec(**kwargs)
        status = self.build_status()
        return self.build_entity(
            project=project,
            uuid=uuid,
            run=run,
            kind=kind,
            metadata=metadata,
            spec=spec,
            status=status,
            extensions=extensions,
        )

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the project, the identifier, the run and the extensions to
        the common fields.
        """
        return {
            **super()._parse_dict(obj),
            "project": obj.get("project"),
            "uuid": build_uuid(obj.get("id")),
            "run": obj.get("run"),
            "extensions": obj.get("extensions"),
        }
