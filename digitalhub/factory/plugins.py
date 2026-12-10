# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass
from types import FunctionType

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder


@dataclass(frozen=True)
class CrudPlugin:
    """
    Declaration for a public shortcut.
    """

    function: FunctionType
    validate_entity_project: bool = False
    inject_context: bool = False

    @property
    def name(self) -> str:
        """
        Return the public name of the shortcut function.
        """
        return self.function.__name__


@dataclass(frozen=True)
class EntityPlugin:
    """
    Registration bundle for an entity kind and its optional runtime support.

    ``runtime_builder`` is the ``"package.module:Class"`` path of the runtime
    builder, imported when a run executes: the entity registers even where the
    runtime's execution dependencies are missing, and the import error is
    reported, with its cause, when the runtime is used.
    """

    builder: type[EntityBuilder]
    shortcuts: tuple[CrudPlugin, ...] = ()
    runtime_builder: str | None = None

    @property
    def kind(self) -> str:
        """
        Return the entity kind declared by the builder.
        """
        return self.builder.ENTITY_KIND
