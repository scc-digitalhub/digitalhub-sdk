# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from contextlib import AbstractContextManager
from typing import Protocol

from digitalhub.entities._base.context.protocol import ContextEntityProtocol

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.material.files import MaterialFile
    from digitalhub.entities._mixin.material.spec import MaterialSpec
    from digitalhub.entities._mixin.material.status import MaterialStatus
    from digitalhub.entities.extension._base.entity import Extension
    from digitalhub.utils.types import SourcesOrListOfSources


class MaterialProtocol(ContextEntityProtocol, Protocol):
    extensions: list[Extension]

    @property
    def spec(self) -> MaterialSpec: ...

    @property
    def status(self) -> MaterialStatus: ...

    def as_file(self) -> AbstractContextManager[str]: ...

    def download(self, destination: str | None = None, overwrite: bool = False) -> str: ...

    def upload(self, source: SourcesOrListOfSources, keep_dir_structure: bool = False) -> None: ...

    @property
    def files(self) -> list[MaterialFile]: ...
