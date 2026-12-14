# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing_extensions import TypeVar

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.extensions.builder import ExtensionsBuilder
from digitalhub.entities._mixin.runtime_entity.builder import RuntimeEntityBuilder
from digitalhub.entities._mixin.versioned.builder import VersionedBuilder
from digitalhub.entities.function._base.entity import Function

# A runtime builder that builds its own function class declares it, for
# example ``FunctionBuilder[FunctionFlower]``.
FunctionT_co = TypeVar("FunctionT_co", bound=Function, default=Function, covariant=True)


class FunctionBuilder(ExtensionsBuilder[FunctionT_co], VersionedBuilder[FunctionT_co], RuntimeEntityBuilder):
    """
    Function builder.
    """

    ENTITY_TYPE = EntityTypes.FUNCTION.value
