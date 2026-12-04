# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.context import Context
from digitalhub.stores.data.api import get_default_store_uri
from digitalhub.stores.session import get_session

if typing.TYPE_CHECKING:
    from digitalhub.entities.project._base.entity import Project


def register_project(project: Project) -> None:
    """
    Keep the data of a project read from Core in its project session.
    """
    get_session().project(project.name).remember(project.spec.config, project.spec.source)


def get_context(project: str) -> Context:
    """
    Return the context of a project, without calling Core.
    """
    return Context(get_session().project(project))


def get_default_store(project: str) -> str:
    """Resolve the project's default file store, falling back to client settings."""
    return get_default_store_uri(get_context(project).config)


def delete_context(project: str) -> None:
    """
    Drop the project session of a project.
    """
    get_session().forget_project(project)
