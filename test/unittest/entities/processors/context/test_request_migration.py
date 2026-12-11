# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import digitalhub.entities._processors.context.crud as context_crud_module
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor


def _context(monkeypatch) -> Mock:
    """Fake project context, whose client the processor resolves."""
    context = Mock(name="context")
    context.name = "demo"
    monkeypatch.setattr(context_crud_module, "resolve_client", Mock(return_value=context.client))
    monkeypatch.setattr(context_crud_module.entity_factory, "build_entity_from_dict", Mock(return_value="entity"))
    return context


def _entity(entity_dict: dict) -> SimpleNamespace:
    return SimpleNamespace(
        project="demo",
        ENTITY_TYPE="artifact",
        id="artifact-id",
        to_dict=Mock(return_value=entity_dict),
        _update_attributes=Mock(),
    )


def test_create_context_entity_posts_to_the_collection(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.post.return_value = {"id": "artifact-id"}
    entity_dict = {"name": "artifact"}

    ContextEntityCRUDProcessor().create_context_entity(_entity(entity_dict))

    context.client.post.assert_called_once_with("/api/v1/-/demo/artifacts", payload=entity_dict)


def test_read_context_entity_by_name_uses_first_list_result(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.first.return_value = {"name": "artifact"}

    result = ContextEntityCRUDProcessor().read_context_entity("artifact", entity_type="artifact", project="demo")

    assert result == "entity"
    context_crud_module.entity_factory.build_entity_from_dict.assert_called_once_with(
        {"name": "artifact"}, entity_type="artifact"
    )
    context.client.first.assert_called_once_with("/api/v1/-/demo/artifacts", params={"name": "artifact"})


def test_read_context_entity_by_id_gets_the_entity(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.get.return_value = {"id": "artifact-id"}

    result = ContextEntityCRUDProcessor().read_context_entity(
        "artifact", entity_type="artifact", project="demo", entity_id="artifact-id"
    )

    assert result == "entity"
    context.client.get.assert_called_once_with("/api/v1/-/demo/artifacts/artifact-id")


def test_read_context_entity_versions_lists_every_version(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.list.return_value = [{"key": "store://demo/artifact/artifact/artifact:artifact-id"}]

    result = ContextEntityCRUDProcessor().read_context_entity_versions(
        "artifact", entity_type="artifact", project="demo"
    )

    assert result == ["entity"]
    context.client.list.assert_called_once_with(
        "/api/v1/-/demo/artifacts", params={"versions": "all", "name": "artifact"}
    )


def test_list_context_entities_sends_the_set_filters(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.list.return_value = [{"name": "artifact"}]

    result = ContextEntityCRUDProcessor().list_context_entities(
        "demo",
        "artifact",
        q="ready",
        labels=["production"],
    )

    assert result == ["entity"]
    context.client.list.assert_called_once_with(
        "/api/v1/-/demo/artifacts", params={"q": "ready", "labels": ["production"]}
    )


def test_update_context_entity_puts_the_entity(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.put.return_value = {"id": "artifact-id"}
    entity_dict = {"status": {"state": "READY"}}

    ContextEntityCRUDProcessor().update_context_entity(_entity(entity_dict))

    context.client.put.assert_called_once_with("/api/v1/-/demo/artifacts/artifact-id", payload=entity_dict)


def test_patch_context_entity_sends_the_payload_with_the_identity_and_no_extensions(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.patch.return_value = {"id": "artifact-id"}
    entity = _entity({})
    entity.kind = "artifact"
    entity.name = "my-artifact"

    ContextEntityCRUDProcessor().patch_context_entity(entity, {"status": {"state": "READY"}})

    context.client.patch.assert_called_once_with(
        "/api/v1/-/demo/artifacts/artifact-id",
        payload={
            "kind": "artifact",
            "name": "my-artifact",
            "project": "demo",
            "extensions": None,
            "status": {"state": "READY"},
        },
    )
    entity._update_attributes.assert_called_once_with("entity")


def test_delete_context_entity_all_versions_sends_name_and_cascade(monkeypatch) -> None:
    context = _context(monkeypatch)
    context.client.delete.return_value = {"deleted": True}

    result = ContextEntityCRUDProcessor().delete_context_entity(
        "artifact",
        project="demo",
        entity_type="artifact",
        delete_all_versions=True,
        cascade=True,
    )

    assert result == {"deleted": True}
    context.client.delete.assert_called_once_with(
        "/api/v1/-/demo/artifacts", params={"cascade": "true", "name": "artifact"}
    )


def test_read_context_entity_by_key_builds_with_the_type_of_the_key(monkeypatch) -> None:
    # A kind whose runtime is not installed has no builder: without the type
    # of the key, read_context_entity(key) failed, for example when exporting
    # a project, and the import by key now relies on it.
    context = _context(monkeypatch)
    context.client.get.return_value = {"id": "function-id"}

    ContextEntityCRUDProcessor().read_context_entity("store://demo/function/not-installed/f:function-id")

    context_crud_module.entity_factory.build_entity_from_dict.assert_called_once_with(
        {"id": "function-id"}, entity_type="function"
    )
