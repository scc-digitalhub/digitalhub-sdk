# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.context.builder import ContextEntityT_co
from digitalhub.entities._base.entity.builder import EntityBuilder


class VersionedBuilder(EntityBuilder[ContextEntityT_co]):
    """
    Helper builder for entities with versioned identity fields.
    """

    def build(
        self,
        kind: str,
        project: str,
        name: str,
        *,
        uuid: str | None = None,
        version: str | None = None,
        description: str | None = None,
        labels: list[str] | None = None,
        embedded: bool = False,
        **kwargs,
    ) -> ContextEntityT_co:
        """
        Create a new object.
        """
        name = self.build_name(name)
        metadata = self.build_metadata(
            project=project,
            name=name,
            version=version,
            description=description,
            labels=labels,
            embedded=embedded,
        )
        return self.build_entity(
            project=project,
            name=name,
            uuid=self.build_uuid(uuid),
            kind=kind,
            metadata=metadata,
            spec=self.build_spec(**kwargs),
            status=self.build_status(),
        )

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the project, the name and the identifier to the common fields.
        """
        return {
            **super()._parse_dict(obj),
            "project": obj.get("project"),
            "name": self.build_name(obj["name"]),
            "uuid": self.build_uuid(obj.get("id")),
        }
