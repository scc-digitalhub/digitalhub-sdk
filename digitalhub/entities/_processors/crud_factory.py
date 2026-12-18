# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import builtins
import typing
from typing import Any, Generic, TypeVar
from urllib.parse import urlparse

from digitalhub.context.api import get_default_store
from digitalhub.entities._commons.enums import State
from digitalhub.entities._commons.keys import is_valid_key
from digitalhub.entities._commons.utils import build_log_name_from_source, build_log_path_from_source, ensure_instance
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._mixin.material.utils import build_register_name, build_sql_path, kind_warning
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.factory.registry import registry
from digitalhub.utils.file_utils import eval_local_source
from digitalhub.utils.types import SourcesOrListOfSources
from digitalhub.utils.uri_utils import has_sql_scheme

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities.artifact._base.entity import Artifact
    from digitalhub.entities.dataitem._base.entity import Dataitem
    from digitalhub.entities.function._base.entity import Function
    from digitalhub.entities.model._base.entity import Model
    from digitalhub.entities.workflow._base.entity import Workflow


EntityT = TypeVar("EntityT", bound="ContextEntity")
ExecutableEntityT = TypeVar("ExecutableEntityT", bound="Function | Workflow")
MaterialEntityT = TypeVar("MaterialEntityT", bound="Artifact | Dataitem | Model")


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
    ) -> None:
        self.entity_class = entity_class
        self.entity_type = entity_class.ENTITY_TYPE
        self.unversioned = unversioned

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
        if self.unversioned and not is_valid_key(identifier):
            entity_id = identifier
        entity = ContextEntityCRUDProcessor().read_context_entity(
            identifier=identifier,
            entity_type=self.entity_type,
            project=project,
            entity_id=entity_id,
        )
        return ensure_instance(entity, self.entity_class)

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
        entity = ContextEntityCRUDProcessor().import_context_entity(file, key, reset_id, context)
        return ensure_instance(entity, self.entity_class)

    def load(self, file: str, context: str | None = None) -> EntityT:
        return ensure_instance(ContextEntityCRUDProcessor().load_context_entity(file, context), self.entity_class)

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


class ExecutableEntityCRUD(ContextEntityCRUD[ExecutableEntityT]):
    """Import and load of executables, which bring their tasks."""

    def import_entity(
        self,
        file: str | None = None,
        key: str | None = None,
        reset_id: bool = False,
        context: str | None = None,
    ) -> ExecutableEntityT:
        return ContextEntityExecutableProcessor().import_executable_entity(
            self.entity_class, file, key, reset_id, context
        )

    def load(self, file: str, context: str | None = None) -> ExecutableEntityT:
        return ContextEntityExecutableProcessor().load_executable_entity(self.entity_class, file, context)


class MaterialEntityCRUD(ContextEntityCRUD[MaterialEntityT]):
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
    ) -> MaterialEntityT:
        kwargs = {key: value for key, value in kwargs.items() if value is not None}
        keep_dir_structure = kwargs.pop("keep_dir_structure", False)
        eval_local_source(source)
        if name is None:
            name = build_log_name_from_source(source)
        if path is None:
            default_store = get_default_store(project)
            kwargs["uuid"] = build_uuid(kwargs.get("uuid"))
            path = build_log_path_from_source(
                project, self.entity_type, name, kwargs["uuid"], source, default_store=default_store
            )
        processor = ContextEntityMaterialProcessor()
        entity = processor.create_material_entity(
            self.entity_class,
            drop_existing,
            project=project,
            name=name,
            kind=kind,
            path=path,
            version=version,
            description=description,
            labels=labels,
            **kwargs,
        )
        processor.upload_material(entity, source, keep_dir_structure)
        return entity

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
    ) -> MaterialEntityT:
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
        builder = registry.get_entity_builder(entity_kind, entity_type=self.entity_type)
        declared_scheme = urlparse(source).scheme in builder.ENTITY_SCHEMES
        if not declared_scheme and has_sql_scheme(source):
            source = build_sql_path(project, source)
        name = build_register_name(name, source, entity_kind, declared_scheme)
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
