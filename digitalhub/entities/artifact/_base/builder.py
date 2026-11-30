# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.material.builder import MaterialBuilder
from digitalhub.entities.artifact._base.entity import Artifact


class ArtifactBuilder(MaterialBuilder[Artifact]):
    """
    Artifact builder.
    """

    ENTITY_TYPE = EntityTypes.ARTIFACT.value
