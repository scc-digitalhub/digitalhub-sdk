# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities._mixin.material.status import MaterialStatus
from digitalhub.entities.artifact._base.builder import ArtifactBuilder
from digitalhub.entities.artifact._base.entity import Artifact

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities._base.entity.status import Status


@dataclass(frozen=True, kw_only=True)
class ArtifactDef(BuilderDef):
    """An artifact kind: the core classes unless given."""

    entity: type[BaseEntity] = Artifact
    status: type[Status] = MaterialStatus
    base: type[EntityBuilder] = ArtifactBuilder
