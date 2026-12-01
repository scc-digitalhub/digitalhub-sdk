# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._base.context.builder import ContextEntityT_co
from digitalhub.entities._mixin.versioned.builder import VersionedBuilder
from digitalhub.utils.exceptions import EntityError

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.material.protocol import MaterialProtocol


class MaterialBuilder(VersionedBuilder[ContextEntityT_co]):
    """
    Builder of the material entities: artifact, dataitem and model.
    """

    def build(
        self,
        kind: str,
        project: str,
        name: str,
        *,
        path: str | None = None,
        extensions: list[dict] | None = None,
        **kwargs,
    ) -> ContextEntityT_co:
        """
        Create a new object.
        """
        if path is None:
            raise EntityError("Path must be provided.")
        entity = super().build(kind, project, name, path=path, **kwargs)
        if extensions is not None:
            typing.cast("MaterialProtocol", entity).extensions.extend(extensions)
        return entity

    def _parse_dict(self, obj: dict) -> dict:
        """
        Add the extensions to the versioned fields.
        """
        return {**super()._parse_dict(obj), "extensions": obj.get("extensions", [])}
