# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum


class FactoryEnum(Enum):
    """
    Enumeration for factory.
    """

    RUNTIMES_ENTRY_POINT_GROUP = "digitalhub.runtimes"
    REG_ENTITIES = "digitalhub.entities.builders"
    REG_ENTITY_PLUGINS_VAR = "entity_plugins"
    REG_CRUD_PLUGINS_VAR = "crud_plugins"
    REG_GENERIC_ENTITIES_VAR = "generic_entity_builders"
