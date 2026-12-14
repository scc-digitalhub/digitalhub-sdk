# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import Any, Protocol, TypeVar

from digitalhub.entities._commons.keys import EntityKey
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._processors.utils import check_kind_type, resolve_identifier, update_entity_identity
from digitalhub.factory.entity import entity_factory
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import context_path, list_params
from digitalhub.utils.exceptions import BuilderError, EntityAlreadyExistsError, EntityError, EntityNotExistsError
from digitalhub.utils.io_utils import read_yaml, write_yaml
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity


class _StoredEntity(Protocol):
    """What the processor needs to save an entity and update it with the stored state."""

    # Read-only members: entity classes and the entity protocols both match.
    @property
    def ENTITY_TYPE(self) -> str: ...

    @property
    def project(self) -> str: ...

    @property
    def id(self) -> str: ...

    @property
    def key(self) -> str: ...

    @property
    def kind(self) -> str: ...

    @property
    def name(self) -> str: ...

    def to_dict(self) -> dict: ...

    def _update_attributes(self, obj: Any) -> None: ...


StoredEntityT = TypeVar("StoredEntityT", bound=_StoredEntity)

logger = get_logger(__name__)


def warn_discarded_extensions(sent: dict, stored: dict) -> None:
    """Warn about the extensions sent with an entity that Core did not create: it drops them without an error."""
    created = {extension.get("id") for extension in stored.get("extensions") or []}
    discarded = [
        extension.get("name") or extension["kind"]
        for extension in sent.get("extensions") or []
        if extension.get("id") not in created
    ]
    if discarded:
        names = ", ".join(discarded)
        logger.warning(f"Core did not create the extensions {names} of {sent.get('key')}: check kind and spec.")


class ContextEntityCRUDProcessor:
    def create_context_entity(self, obj: StoredEntityT) -> StoredEntityT:
        """Create ``obj`` in the backend and update it with the stored state."""
        payload = obj.to_dict()
        stored = resolve_client(obj.project).post(context_path(obj.project, obj.ENTITY_TYPE), payload=payload)
        warn_discarded_extensions(payload, stored)
        obj._update_attributes(entity_factory.build_entity_from_dict(stored, entity_type=obj.ENTITY_TYPE))
        return obj

    def build_context_entity_from_params(self, entity_type: str, **kwargs) -> ContextEntity:
        """Build an entity of ``entity_type`` from parameters, ready to be created."""
        entity_kind = kwargs.get("kind")
        if entity_kind is None:
            raise BuilderError("Missing 'kind' parameter.")
        check_kind_type(entity_kind, entity_type)
        obj: ContextEntity = entity_factory.build_entity_from_params(entity_type=entity_type, **kwargs)
        obj._post_create_hook_before_save()
        return obj

    def create_context_entity_from_params(self, entity_type: str, **kwargs) -> ContextEntity:
        """Build an entity of ``entity_type`` from parameters, then create it."""
        return self.create_context_entity(self.build_context_entity_from_params(entity_type, **kwargs))

    def export_context_entity(self, obj: ContextEntity) -> str:
        pth = obj._context().ensure_root() / f"{obj.ENTITY_TYPE}s-{obj.id}.yaml"
        write_yaml(pth, obj.to_dict())
        return str(pth)

    def read_context_entity(
        self,
        identifier: str,
        entity_type: str | None = None,
        project: str | None = None,
        entity_id: str | None = None,
    ) -> ContextEntity:
        # The type comes from the key when only the key is given, so that
        # kinds of runtimes that are not installed still read as generic.
        project, entity_type, entity_name, entity_id = resolve_identifier(identifier, project, entity_type, entity_id)
        client = resolve_client(project)
        if entity_id is None:
            obj = client.first(context_path(project, entity_type), params={"name": entity_name})
        else:
            obj = client.get(context_path(project, entity_type, entity_id))
        return entity_factory.build_entity_from_dict(obj, entity_type=entity_type)

    def read_context_entity_versions(
        self,
        identifier: str,
        entity_type: str | None = None,
        project: str | None = None,
    ) -> list[ContextEntity]:
        project, entity_type, entity_name, _ = resolve_identifier(identifier, project, entity_type)
        if entity_name is None:
            raise ValueError(f"Entity '{identifier}' has no name, so it has no versions.")
        objs = resolve_client(project).list(
            context_path(project, entity_type), params={"versions": "all", "name": entity_name}
        )
        return [
            entity_factory.build_entity_from_dict(o, entity_type=EntityKey.parse(o["key"]).entity_type) for o in objs
        ]

    def import_context_entity(
        self,
        file: str | None = None,
        key: str | None = None,
        reset_id: bool = False,
        context: str | None = None,
    ) -> ContextEntity:
        if file is not None and key is None:
            dict_obj = read_yaml(file)
        elif key is not None and file is None:
            dict_obj = self.read_context_entity(key).to_dict()
        else:
            raise ValueError("Provide key or file, not both or none.")

        dict_obj["status"] = {}

        if context is None:
            context = dict_obj["project"]

        entity_type = EntityKey.parse(dict_obj["key"]).entity_type

        obj = entity_factory.build_entity_from_dict(dict_obj, entity_type=entity_type)
        update_entity_identity(obj, context, build_uuid() if reset_id else None)
        try:
            return self.create_context_entity(obj)
        except EntityAlreadyExistsError:
            raise EntityError(f"Entity {obj.name} already exists. If you want to update it, use load instead.")

    def load_context_entity(
        self,
        file: str,
        context: str | None = None,
    ) -> ContextEntity:
        dict_obj: dict = read_yaml(file)
        entity_type = EntityKey.parse(dict_obj["key"]).entity_type
        obj: ContextEntity = entity_factory.build_entity_from_dict(dict_obj, entity_type=entity_type)
        if context is not None:
            update_entity_identity(obj, context)
        try:
            return self.update_context_entity(obj)
        except EntityNotExistsError:
            return self.create_context_entity(obj)

    def list_context_entities(
        self,
        project: str,
        entity_type: str,
        **kwargs,
    ) -> list[ContextEntity]:
        objs = resolve_client(project).list(context_path(project, entity_type), params=list_params(**kwargs))
        return [entity_factory.build_entity_from_dict(o, entity_type=entity_type) for o in objs]

    def update_context_entity(self, obj: StoredEntityT) -> StoredEntityT:
        """Update ``obj`` in the backend, leaving its stored extensions, and update it with the stored state."""
        payload = obj.to_dict()
        if "extensions" in payload:
            payload["extensions"] = None
        stored = resolve_client(obj.project).put(context_path(obj.project, obj.ENTITY_TYPE, obj.id), payload=payload)
        obj._update_attributes(entity_factory.build_entity_from_dict(stored, entity_type=obj.ENTITY_TYPE))
        return obj

    def patch_context_entity(self, obj: StoredEntityT, payload: dict) -> StoredEntityT:
        """Merge ``payload`` into ``obj`` in the backend and update it with the stored state."""
        body = {"kind": obj.kind, "name": obj.name, "project": obj.project, "extensions": None, **payload}
        stored = resolve_client(obj.project).patch(context_path(obj.project, obj.ENTITY_TYPE, obj.id), payload=body)
        obj._update_attributes(entity_factory.build_entity_from_dict(stored, entity_type=obj.ENTITY_TYPE))
        return obj

    def refresh_context_entity(self, obj: StoredEntityT) -> StoredEntityT:
        """Update ``obj`` with the stored state."""
        obj._update_attributes(self.read_context_entity(obj.key, entity_type=obj.ENTITY_TYPE))
        return obj

    def delete_context_entity(
        self,
        identifier: str,
        project: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        unversioned: bool = False,
        delete_all_versions: bool = False,
        cascade: bool | None = None,
    ) -> dict:
        project, entity_type, entity_name, entity_id = resolve_identifier(identifier, project, entity_type, entity_id)
        params = {} if cascade is None else {"cascade": str(cascade).lower()}
        if unversioned:
            path = context_path(project, entity_type, entity_id if entity_id is not None else identifier)
        elif delete_all_versions:
            if entity_name is None:
                raise ValueError(f"Entity '{identifier}' has no name, so it has no versions to delete.")
            path = context_path(project, entity_type)
            params = {**params, "name": entity_name}
        else:
            if entity_id is None:
                raise ValueError("If `delete_all_versions` is False, `entity_id` must be provided.")
            path = context_path(project, entity_type, entity_id)
        return resolve_client(project).delete(path, params=params)
