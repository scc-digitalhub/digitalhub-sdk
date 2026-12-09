# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.api import get_context
from digitalhub.stores.client.paths import context_path

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity


class ContextEntityControlProcessor:
    """Stop and resume of the entities that Core executes."""

    def stop_entity(self, obj: ContextEntity) -> None:
        get_context(obj.project).client.post(f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/stop", payload={})

    def resume_entity(self, obj: ContextEntity) -> None:
        get_context(obj.project).client.post(f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/resume", payload={})
