# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities.dataitem._base.builder import DataitemBuilder
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.dataitem._base.status import DataitemStatus

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities._base.entity.status import Status


@dataclass(frozen=True, kw_only=True)
class DataitemDef(BuilderDef):
    """A dataitem kind: the core classes unless given."""

    entity: type[BaseEntity] = Dataitem
    status: type[Status] = DataitemStatus
    base: type[EntityBuilder] = DataitemBuilder
