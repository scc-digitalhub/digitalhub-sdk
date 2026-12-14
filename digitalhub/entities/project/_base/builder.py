# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.entity.builder import EntityBuilder
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes
from digitalhub.entities._constructors.metadata import build_metadata
from digitalhub.entities._constructors.name import build_name
from digitalhub.entities.project._base.entity import Project
from digitalhub.entities.project._base.processor import SECTIONS
from digitalhub.entities.project._base.spec import ProjectSpec


class ProjectProjectBuilder(EntityBuilder[Project]):
    """
    ProjectProject builder.
    """

    ENTITY_TYPE = EntityTypes.PROJECT.value
    ENTITY_CLASS = Project
    ENTITY_SPEC_CLASS = ProjectSpec
    ENTITY_STATUS_CLASS = Status
    ENTITY_KIND = EntityKinds.PROJECT_PROJECT.value

    def build(
        self,
        name: str,
        kind: str,
        description: str | None = None,
        labels: list[str] | None = None,
        config: dict | None = None,
        context: str | None = None,
        extensions: list[dict] | None = None,
        **kwargs,
    ) -> Project:
        """
        Create a new object.
        """
        name = build_name(name)
        metadata = build_metadata(
            project=name,
            name=name,
            description=description,
            labels=labels,
        )
        spec = self.build_spec(
            config=config,
            **kwargs,
        )
        status = self.build_status()
        project = self.build_entity(
            name=name,
            kind=kind,
            metadata=metadata,
            spec=spec,
            status=status,
        )
        project._extend_extensions(extensions or [])
        return project

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the name and the extensions to the common fields. The entities
        that Core lists in the spec are left out: the project does not keep them.
        """
        spec = {key: value for key, value in obj.get("spec", {}).items() if key not in SECTIONS}
        return {
            **super()._parse_dict({**obj, "spec": spec}),
            "name": build_name(obj["name"]),
            "extensions": obj.get("extensions", []),
        }
