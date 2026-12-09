# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import digitalhub.entities.secret._base.processor as secret_module
from digitalhub.entities.secret._base.processor import SecretProcessor


def _context() -> tuple[SimpleNamespace, Mock, object]:
    client = Mock()
    context = SimpleNamespace(name="context-project", client=client)
    return context, client, object()


def test_read_secret_value_gets_the_secret_data(monkeypatch) -> None:
    context, client, _ = _context()
    client.get.return_value = {"token": "secret"}
    monkeypatch.setattr(secret_module, "resolve_client", Mock(return_value=context.client))
    entity = SimpleNamespace(
        project="project",
        ENTITY_TYPE="secret",
        name="token",
    )

    result = SecretProcessor().read_secret_value(entity)

    assert result == "secret"
    client.get.assert_called_once_with("/api/v1/-/project/secrets/data", params={"keys": "token"})


def test_set_secret_value_puts_the_secret_data(monkeypatch) -> None:
    context, client, _ = _context()
    monkeypatch.setattr(secret_module, "resolve_client", Mock(return_value=context.client))
    entity = SimpleNamespace(
        project="project",
        ENTITY_TYPE="secret",
        name="token",
    )

    result = SecretProcessor().set_secret_value(entity, "secret")

    assert result is None
    client.put.assert_called_once_with("/api/v1/-/project/secrets/data", payload={"token": "secret"})
