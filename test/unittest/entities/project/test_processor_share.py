# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.project._base.processor as special_ops_module
from digitalhub.entities.project._base.processor import ProjectProcessor


def test_unshare_finds_user_after_first_acl_entry(monkeypatch) -> None:
    client = Mock()
    client.get.return_value = [
        {"id": "alice-id", "user": "alice"},
        {"id": "bob-id", "user": "bob"},
    ]
    monkeypatch.setattr(special_ops_module, "resolve_client", Mock(return_value=client))

    ProjectProcessor().share_project_entity(
        entity_type="project",
        entity_name="example",
        user="bob",
        unshare=True,
    )

    client.get.assert_called_once_with("/api/v1/projects/example/share")
    client.delete.assert_called_once_with("/api/v1/projects/example/share", params={"user": "bob", "id": "bob-id"})


def test_share_creates_access_with_built_parameters(monkeypatch) -> None:
    client = Mock()
    monkeypatch.setattr(special_ops_module, "resolve_client", Mock(return_value=client))

    result = ProjectProcessor().share_project_entity(
        entity_type="project",
        entity_name="example",
        user="alice",
        role="reader",
    )

    assert result is None
    client.post.assert_called_once_with(
        "/api/v1/projects/example/share", payload={}, params={"user": "alice", "role": "reader"}
    )


def test_unshare_raises_when_user_has_no_access(monkeypatch) -> None:
    client = Mock()
    client.get.return_value = [{"id": "alice-id", "user": "alice"}]
    monkeypatch.setattr(special_ops_module, "resolve_client", Mock(return_value=client))

    with pytest.raises(ValueError, match="User 'bob' does not have access to project"):
        ProjectProcessor().share_project_entity(
            entity_type="project",
            entity_name="example",
            user="bob",
            unshare=True,
        )
