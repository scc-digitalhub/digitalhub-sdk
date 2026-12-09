# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.api import get_context
from digitalhub.entities._commons.keys import EntityKey, is_valid_key
from digitalhub.entities._mixin.unversioned.mixin import UnversionedMixin
from digitalhub.entities._mixin.versioned.mixin import VersionedMixin
from digitalhub.factory.entity import entity_factory
from digitalhub.utils.exceptions import BuilderError, EntityError

if typing.TYPE_CHECKING:
    from digitalhub.context.context import Context
    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities._mixin.executable.protocol import ExecutableProtocol


def resolve_identifier(
    identifier: str,
    project: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
) -> tuple[Context, str, str | None, str | None]:
    """Context, type, name and id of an entity given by key, or by name or id with project and type."""
    if is_valid_key(identifier):
        key = EntityKey.parse(identifier)
        _check_key(key, project, entity_type)
        return get_context(key.project), key.entity_type, key.name, key.id
    if project is None:
        raise EntityError("Specify project if you do not specify entity key.")
    if entity_type is None:
        raise ValueError("Project and entity type must be specified.")
    return get_context(project), entity_type, identifier, entity_id


def _check_key(key: EntityKey, project: str | None, entity_type: str | None = None) -> None:
    """
    Reject a key that contradicts the project or entity type passed with it.

    The key decides what is read or deleted: an argument it contradicts was
    once ignored, so ``delete_artifact()`` with the key of a model deleted
    the model, and a project-bound shortcut reached other projects.
    """
    if project is not None and project != key.project:
        raise ValueError(f"Key '{key}' belongs to project '{key.project}', not '{project}'.")
    if entity_type is not None and entity_type != key.entity_type:
        raise ValueError(f"Key '{key}' is of type '{key.entity_type}', not '{entity_type}'.")


def update_entity_identity(
    entity: ContextEntity | ExecutableProtocol,
    project: str,
    new_id: str | None = None,
) -> None:
    entity.project = project
    entity.metadata.project = project
    if new_id is not None:
        entity.id = new_id
        entity.metadata.version = new_id

    if isinstance(entity, VersionedMixin):
        entity._init_versioned_identity(project, entity.name, entity.id, entity.kind)
    elif isinstance(entity, UnversionedMixin):
        entity._init_unversioned_identity(project, entity.id, entity.kind)
    else:
        raise EntityError(f"Entity '{type(entity).__name__}' has no supported identity initializer.")


def check_kind_type(kind: str, entity_type: str) -> None:
    """
    Raise ValueError if the kind belongs to another entity type; a kind not installed passes.
    """
    try:
        expected_type = entity_factory.get_entity_type_from_kind(kind)
    except BuilderError:
        return
    if entity_type != expected_type:
        raise ValueError(f"Entity kind '{kind}' does not match expected type '{expected_type}'.")
