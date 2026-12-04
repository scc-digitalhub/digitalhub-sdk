# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import digitalhub.entities._processors.context.control as control_module
from digitalhub.entities._processors.context.control import ContextEntityControlProcessor


def test_stop_entity_posts_to_stop_with_the_reason(monkeypatch) -> None:
    client = Mock()
    monkeypatch.setattr(control_module, "get_context", Mock(return_value=SimpleNamespace(client=client)))

    result = ContextEntityControlProcessor().stop_entity("project", "trigger", "trigger-id", reason="cancelled")

    assert result is None
    client.post.assert_called_once_with(
        "/api/v1/-/project/triggers/trigger-id/stop", payload={}, params={"reason": "cancelled"}
    )


def test_resume_entity_posts_to_resume_with_the_reason(monkeypatch) -> None:
    client = Mock()
    monkeypatch.setattr(control_module, "get_context", Mock(return_value=SimpleNamespace(client=client)))

    result = ContextEntityControlProcessor().resume_entity("project", "run", "run-id", reason="retry")

    assert result is None
    client.post.assert_called_once_with("/api/v1/-/project/runs/run-id/resume", payload={}, params={"reason": "retry"})
