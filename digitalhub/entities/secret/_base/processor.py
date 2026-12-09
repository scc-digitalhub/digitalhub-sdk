# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import context_path

if typing.TYPE_CHECKING:
    from digitalhub.entities.secret._base.entity import Secret


class SecretProcessor:
    def read_secret_value(self, obj: Secret) -> str:
        data = resolve_client(obj.project).get(
            f"{context_path(obj.project, obj.ENTITY_TYPE)}/data", params={"keys": obj.name}
        )
        return data[obj.name]

    def set_secret_value(self, obj: Secret, value: str) -> None:
        resolve_client(obj.project).put(f"{context_path(obj.project, obj.ENTITY_TYPE)}/data", payload={obj.name: value})
