# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.factory.entity import entity_factory
from digitalhub.stores.client.common.enums import ApiType, BackendOp
from digitalhub.stores.client.compiler.operation import ClientOp
from digitalhub.stores.client.compiler.targets import BaseEntityTarget
from digitalhub.stores.client.factory import resolve_client
from digitalhub.stores.data.api import get_default_store_uri
from digitalhub.stores.session import get_session
from digitalhub.utils.exceptions import ContextError, EntityNotExistsError

if typing.TYPE_CHECKING:
    from digitalhub.context.context import Context
    from digitalhub.entities.project._base.entity import Project


def build_context(project: Project) -> Context:
    """
    Build the context of a project in the session, or update the existing one, and return it.
    """
    return get_session().contexts.build(project)


def get_context(project: str) -> Context:
    """
    Return the context of a project, reading the project from the backend if the session has none.
    """
    try:
        return get_session().contexts.get(project)
    except ContextError:
        pass
    try:
        obj = resolve_client().execute(
            ClientOp(
                category=ApiType.BASE,
                operation=BackendOp.READ,
                target=BaseEntityTarget(EntityTypes.PROJECT.value, project),
            )
        )
    except EntityNotExistsError:
        raise ContextError(f"Project '{project}' not found.")
    # The project entity imports this module through its processor: the class is only promised.
    return build_context(entity_factory.build_entity_from_dict(obj))  # ty: ignore[invalid-argument-type]


def get_default_store(project: str) -> str:
    """Resolve the project's default file store, falling back to client settings."""
    return get_default_store_uri(get_context(project).config)


def delete_context(project: str) -> None:
    """
    Delete the context for a given project name.
    """
    get_session().contexts.remove(project)
