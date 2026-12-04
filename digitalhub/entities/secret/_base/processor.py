# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._processors.utils import get_context
from digitalhub.stores.client.paths import context_path

if typing.TYPE_CHECKING:
    from digitalhub.entities.secret._base.entity import Secret


class SecretProcessor:
    def read_secret_value(self, obj: Secret) -> str:
        data = get_context(obj.project).client.get(
            f"{context_path(obj.project, obj.ENTITY_TYPE)}/data", params={"keys": obj.name}
        )
        return data[obj.name]

    def set_secret_value(self, obj: Secret, value: str) -> None:
        get_context(obj.project).client.put(
            f"{context_path(obj.project, obj.ENTITY_TYPE)}/data", payload={obj.name: value}
        )
