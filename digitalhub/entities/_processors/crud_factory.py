# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import builtins
import typing
from typing import Any, Generic, TypeVar

from digitalhub.entities._commons.enums import State
from digitalhub.entities._commons.utils import build_log_name_from_source, ensure_instance
from digitalhub.entities._mixin.material.utils import build_register_name, build_sql_path, kind_warning
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.utils.file_utils import eval_local_source
from digitalhub.utils.types import SourcesOrListOfSources
from digitalhub.utils.uri_utils import has_sql_scheme

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity


EntityT = TypeVar("EntityT", bound="ContextEntity")


class ContextEntityCRUD(Generic[EntityT]):
    """
    Shared CRUD operations for typed context entity shortcut modules.

    The entity class gives the entity type and the static type of the results,
    and every entity built from the backend is checked against it.
    """

    def __init__(
        self,
        entity_class: type[EntityT],
        *,
        unversioned: bool = False,
        executable: bool = False,
    ) -> None:
        self.entity_class = entity_class
        self.entity_type = entity_class.ENTITY_TYPE
        self.unversioned = unversioned
        self.executable = executable

    def create(self, **kwargs: Any) -> EntityT:
        return ensure_instance(
            ContextEntityCRUDProcessor().create_context_entity_from_params(entity_type=self.entity_type, **kwargs),
            self.entity_class,
        )

    def get(
        self,
        identifier: str,
        project: str | None = None,
        entity_id: str | None = None,
    ) -> EntityT:
        processor = ContextEntityCRUDProcessor()
        reader = processor.read_unversioned_entity if self.unversioned else processor.read_context_entity
        read_kwargs = {
            "identifier": identifier,
            "entity_type": self.entity_type,
            "project": project,
        }
        if not self.unversioned or entity_id is not None:
            read_kwargs["entity_id"] = entity_id
        return ensure_instance(reader(**read_kwargs), self.entity_class)

    # In the class body ``list`` is the method below: annotations use the builtin.
    def get_versions(self, identifier: str, project: str | None = None) -> builtins.list[EntityT]:
        versions = ContextEntityCRUDProcessor().read_context_entity_versions(
            identifier=identifier,
            entity_type=self.entity_type,
            project=project,
        )
        return [ensure_instance(entity, self.entity_class) for entity in versions]

    def list(self, project: str, **filters: Any) -> builtins.list[EntityT]:
        entities = ContextEntityCRUDProcessor().list_context_entities(
            project=project, entity_type=self.entity_type, **filters
        )
        return [ensure_instance(entity, self.entity_class) for entity in entities]

    def import_entity(
        self,
        file: str | None = None,
        key: str | None = None,
        reset_id: bool = False,
        context: str | None = None,
    ) -> EntityT:
        if self.executable:
            entity = ContextEntityExecutableProcessor().import_executable_entity(file, key, reset_id, context)
        else:
            entity = ContextEntityCRUDProcessor().import_context_entity(file, key, reset_id, context)
        return ensure_instance(entity, self.entity_class)

    def load(self, file: str) -> EntityT:
        if self.executable:
            entity = ContextEntityExecutableProcessor().load_executable_entity(file)
        else:
            entity = ContextEntityCRUDProcessor().load_context_entity(file)
        return ensure_instance(entity, self.entity_class)

    def update(self, entity: EntityT) -> EntityT:
        return ContextEntityCRUDProcessor().update_context_entity(entity)

    def delete(
        self,
        identifier: str,
        project: str | None = None,
        entity_id: str | None = None,
        **options: Any,
    ) -> dict:
        if self.unversioned:
            options["unversioned"] = True
        return ContextEntityCRUDProcessor().delete_context_entity(
            identifier=identifier,
            entity_type=self.entity_type,
            project=project,
            entity_id=entity_id,
            **options,
        )


class MaterialEntityCRUD(ContextEntityCRUD[EntityT]):
    """Shared create, log, and register operations for material entities."""

    def log(
        self,
        *,
        project: str,
        kind: str,
        source: SourcesOrListOfSources,
        name: str | None = None,
        drop_existing: bool = False,
        path: str | None = None,
        version: str | None = None,
        description: str | None = None,
        labels: list[str] | None = None,
        **kwargs: Any,
    ) -> EntityT:
        kwargs = {key: value for key, value in kwargs.items() if value is not None}
        eval_local_source(source)
        if name is None:
            name = build_log_name_from_source(source)
        processor = ContextEntityMaterialProcessor()
        kwargs = processor.build_log_kwargs(
            project,
            name,
            entity_type=self.entity_type,
            source=source,
            path=path,
            **kwargs,
        )
        return ensure_instance(
            processor.log_material_entity(
                source=source,
                project=project,
                name=name,
                kind=kind,
                drop_existing=drop_existing,
                entity_type=self.entity_type,
                version=version,
                description=description,
                labels=labels,
                **kwargs,
            ),
            self.entity_class,
        )

    def register(
        self,
        *,
        project: str,
        source: SourcesOrListOfSources,
        entity_kind: str,
        name: str | None = None,
        uuid: str | None = None,
        version: str | None = None,
        description: str | None = None,
        labels: list[str] | None = None,
        embedded: bool = False,
        extensions: list[dict] | None = None,
        **kwargs: Any,
    ) -> EntityT:
        kwargs = {key: value for key, value in kwargs.items() if value is not None}
        kind_warning(
            requested_kind=kwargs.pop("kind", None),
            set_kind=entity_kind,
            entity_type=self.entity_type,
        )
        if isinstance(source, list):
            if len(source) != 1:
                raise ValueError(f"register_{self.entity_type} requires a single source path.")
            source = source[0]
        if has_sql_scheme(source):
            source = build_sql_path(project, source)
        name = build_register_name(name, source, entity_kind)
        processor = ContextEntityCRUDProcessor()
        entity = processor.build_context_entity_from_params(
            entity_type=self.entity_type,
            project=project,
            name=name,
            kind=entity_kind,
            uuid=uuid,
            version=version,
            description=description,
            labels=labels,
            embedded=embedded,
            path=source,
            extensions=extensions,
            **kwargs,
        )
        entity = ensure_instance(entity, self.entity_class)
        entity.status.state = State.READY.value
        return processor.create_context_entity(entity)
