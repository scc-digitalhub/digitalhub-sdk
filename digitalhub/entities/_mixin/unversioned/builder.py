# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.context.builder import ContextEntityT_co
from digitalhub.entities._base.entity.builder import EntityBuilder
from digitalhub.entities._constructors.uuid import build_uuid


class UnversionedBuilder(EntityBuilder[ContextEntityT_co]):
    """
    Helper builder for entities whose name is derived from the identifier.
    """

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the project and the identifier to the common fields.
        """
        return {
            **super()._parse_dict(obj),
            "project": obj.get("project"),
            "uuid": build_uuid(obj.get("id")),
        }
