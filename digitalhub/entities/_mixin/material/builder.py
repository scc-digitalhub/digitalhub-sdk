# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.context.builder import ContextEntityT_co
from digitalhub.entities._mixin.extensions.builder import ExtensionsBuilder
from digitalhub.entities._mixin.versioned.builder import VersionedBuilder
from digitalhub.utils.exceptions import EntityError


class MaterialBuilder(ExtensionsBuilder[ContextEntityT_co], VersionedBuilder[ContextEntityT_co]):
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
        **kwargs,
    ) -> ContextEntityT_co:
        """
        Create a new object.
        """
        if path is None:
            raise EntityError("Path must be provided.")
        return super().build(kind, project, name, path=path, **kwargs)
