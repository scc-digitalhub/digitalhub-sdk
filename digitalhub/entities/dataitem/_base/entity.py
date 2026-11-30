# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from typing_extensions import TypeVar

from digitalhub.entities._base.context.entity import ContextEntity
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.material.mixin import MaterialMixin
from digitalhub.entities._mixin.versioned.mixin import VersionedMixin

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.material.spec import MaterialSpec
    from digitalhub.entities.dataitem._base.status import DataitemStatus


DataitemSpecT_co = TypeVar("DataitemSpecT_co", bound="MaterialSpec", default="MaterialSpec", covariant=True)
DataitemStatusT_co = TypeVar("DataitemStatusT_co", bound="DataitemStatus", default="DataitemStatus", covariant=True)


class Dataitem(ContextEntity[DataitemSpecT_co, DataitemStatusT_co], VersionedMixin, MaterialMixin):
    """
    A class representing a dataitem.
    """

    ENTITY_TYPE = EntityTypes.DATAITEM.value
    _obj_attr = (*ContextEntity._obj_attr, *MaterialMixin._obj_attr)

    def __init__(
        self,
        project: str,
        name: str,
        uuid: str,
        kind: str,
        metadata,
        spec,
        status,
        extensions: list[dict] | None = None,
        user: str | None = None,
    ) -> None:
        super().__init__(project, kind, metadata, spec, status, user)
        self._init_versioned_identity(project, name, uuid, kind)
        self._init_extensions(extensions)
