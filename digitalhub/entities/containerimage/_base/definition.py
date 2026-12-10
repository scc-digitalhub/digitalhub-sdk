# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities.containerimage._base.builder import ContainerimageBuilder
from digitalhub.entities.containerimage._base.entity import Containerimage
from digitalhub.entities.containerimage._base.status import ContainerimageStatus

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities._base.entity.status import Status


@dataclass(frozen=True, kw_only=True)
class ContainerimageDef(BuilderDef):
    """A container image kind: the core classes unless given."""

    entity: type[BaseEntity] = Containerimage
    status: type[Status] = ContainerimageStatus
    base: type[EntityBuilder] = ContainerimageBuilder
