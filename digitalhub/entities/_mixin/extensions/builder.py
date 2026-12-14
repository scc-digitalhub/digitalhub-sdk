# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.entity.builder import EntityBuilder, EntityT_co
from digitalhub.entities._commons.utils import ensure_instance
from digitalhub.entities._mixin.extensions.mixin import ExtensionsMixin


class ExtensionsBuilder(EntityBuilder[EntityT_co]):
    """
    Builder of the entities with extensions: the extensions given as
    ``{name, kind, **spec}`` are created by Core with the entity.
    """

    def build(self, *args, extensions: list[dict] | None = None, **kwargs) -> EntityT_co:
        """
        Create a new object.
        """
        entity = super().build(*args, **kwargs)
        ensure_instance(entity, ExtensionsMixin)._extend_extensions(extensions or [])
        return entity

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the extensions to the fields of the entity.
        """
        return {**super()._parse_dict(obj), "extensions": obj.get("extensions", [])}
