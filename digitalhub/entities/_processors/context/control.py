# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._processors.utils import get_context
from digitalhub.stores.client.paths import context_path


class ContextEntityControlProcessor:
    """Processor for shared context entity lifecycle controls."""

    def stop_entity(
        self,
        project: str,
        entity_type: str,
        entity_id: str,
        reason: str | None = None,
    ) -> None:
        self._change_entity_state("stop", project, entity_type, entity_id, reason)

    def resume_entity(
        self,
        project: str,
        entity_type: str,
        entity_id: str,
        reason: str | None = None,
    ) -> None:
        self._change_entity_state("resume", project, entity_type, entity_id, reason)

    @staticmethod
    def _change_entity_state(
        action: str,
        project: str,
        entity_type: str,
        entity_id: str,
        reason: str | None,
    ) -> None:
        get_context(project).client.post(
            f"{context_path(project, entity_type, entity_id)}/{action}",
            payload={},
            params={} if reason is None else {"reason": reason},
        )
