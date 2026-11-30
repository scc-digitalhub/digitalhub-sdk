# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import ClassVar, Protocol

from digitalhub.entities._mixin.source.models import SourceCode

if typing.TYPE_CHECKING:
    from digitalhub.context.context import Context


class SourceSpecProtocol(Protocol):
    source: SourceCode | None


class SourceEntityProtocol(Protocol):
    """What ``SourceEntityMixin`` needs from the entity, whose spec has a ``source``."""

    ENTITY_TYPE: ClassVar[str]
    project: str
    name: str
    id: str

    @property
    def spec(self) -> SourceSpecProtocol: ...

    def _context(self) -> Context: ...
