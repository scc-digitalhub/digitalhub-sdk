# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import Any, ClassVar, Protocol

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.spec import Spec
    from digitalhub.entities._base.entity.status import Status
    from digitalhub.entities._base.metadata.entity import Metadata


class ContextEntityProtocol(Protocol):
    """What the processors and mixins need from a context entity, versioned or not."""

    ENTITY_TYPE: ClassVar[str]
    project: str
    kind: str
    name: str
    id: str
    key: str
    metadata: Metadata
    user: str | None

    # Read-only, so that entities with more precise sections match.
    @property
    def spec(self) -> Spec: ...

    @property
    def status(self) -> Status: ...

    def to_dict(self) -> dict: ...

    def save(self, update: bool = False): ...

    def update(self): ...

    def refresh(self): ...

    def export(self) -> str: ...

    def add_relationship(self, relation: str, dest: str, source: str | None = None) -> None: ...

    def _context(self): ...

    def _post_create_hook_before_save(self) -> None: ...

    def _update_attributes(self, obj: Any) -> None: ...
