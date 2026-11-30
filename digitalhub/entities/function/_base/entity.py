# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._base.context.entity import ContextEntity
from digitalhub.entities._base.entity.entity import SpecT_co, StatusT_co
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.executable.mixin import ExecutableMixin
from digitalhub.entities._mixin.versioned.mixin import VersionedMixin


class Function(ContextEntity[SpecT_co, StatusT_co], VersionedMixin, ExecutableMixin):
    """
    A class representing a function.
    """

    ENTITY_TYPE = EntityTypes.FUNCTION.value

    def __init__(
        self,
        project: str,
        name: str,
        uuid: str,
        kind: str,
        metadata,
        spec,
        status,
        user: str | None = None,
    ) -> None:
        super().__init__(project, kind, metadata, spec, status, user)
        self._init_versioned_identity(project, name, uuid, kind)
