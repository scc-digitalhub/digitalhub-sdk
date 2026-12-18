# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass, field

from digitalhub.factory.plugins import CrudPlugin, EntityPlugin

if typing.TYPE_CHECKING:
    from enum import Enum

    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities._base.entity.spec import Spec
    from digitalhub.entities._base.entity.status import Status


@dataclass(frozen=True)
class BuilderDef:
    """
    The classes an entity kind is made of, from which its builder is generated.
    """

    kind: Enum
    entity: type[BaseEntity]
    spec: type[Spec]
    status: type[Status]
    base: type[EntityBuilder]
    mixins: tuple[type, ...] = field(default=(), kw_only=True)
    shortcuts: tuple[CrudPlugin, ...] = field(default=(), kw_only=True)
    schemes: tuple[str, ...] = field(default=(), kw_only=True)

    def plugin(
        self,
        topology: tuple[type, ...] = (),
        runtime_builder: str | None = None,
    ) -> EntityPlugin:
        """
        Generate the builder class and return the plugin that registers it.
        """

        class Builder(*self.mixins, self.base, *topology):  # ty: ignore[unsupported-base]
            ENTITY_KIND = self.kind.value
            ENTITY_CLASS = self.entity
            ENTITY_SPEC_CLASS = self.spec
            ENTITY_STATUS_CLASS = self.status
            ENTITY_SCHEMES = self.schemes

        return EntityPlugin(builder=Builder, shortcuts=self.shortcuts, runtime_builder=runtime_builder)
