# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.trigger.crud as trigger_crud
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities.trigger._base.entity import Trigger


@pytest.mark.parametrize(
    ("executable_kwargs", "expected_executable", "template"),
    [
        (
            {"function": "store://function"},
            {"function": "store://function"},
            {"custom": "value"},
        ),
        (
            {"workflow": "store://workflow", "function": "store://ignored"},
            {"workflow": "store://workflow"},
            None,
        ),
    ],
)
def test_new_trigger_builds_executable_template(
    executable_kwargs: dict,
    expected_executable: dict,
    template: dict | None,
    monkeypatch,
) -> None:
    entity = Mock(spec=Trigger)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)
    original_template = template.copy() if template is not None else None

    result = trigger_crud.new_trigger(
        project="my-project",
        name="on-demand",
        kind="lifecycle",
        task="store://task",
        uuid="trigger-id",
        description="A trigger",
        labels=["production"],
        embedded=True,
        template=template,
        **executable_kwargs,
    )

    assert result is entity
    expected_template = {
        **({"custom": "value"} if template else {}),
        "task": "store://task",
        **expected_executable,
    }
    create_entity.assert_called_once_with(
        project="my-project",
        name="on-demand",
        kind="lifecycle",
        uuid="trigger-id",
        description="A trigger",
        labels=["production"],
        embedded=True,
        entity_type=EntityTypes.TRIGGER.value,
        task="store://task",
        **expected_executable,
        template=expected_template,
    )
    if template is not None:
        assert template == original_template
        assert create_entity.call_args.kwargs["template"] is not template


def test_new_trigger_requires_function_or_workflow(monkeypatch) -> None:
    create_entity = Mock()
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    with pytest.raises(ValueError, match="Workflow or function must be provided"):
        trigger_crud.new_trigger(
            project="my-project",
            name="trigger",
            kind="lifecycle",
            task="store://task",
        )

    create_entity.assert_not_called()


def test_new_trigger_rejects_non_dictionary_template() -> None:
    with pytest.raises(TypeError, match="Template must be a dictionary"):
        trigger_crud.new_trigger(
            project="my-project",
            name="trigger",
            kind="lifecycle",
            task="store://task",
            function="store://function",
            template="invalid",
        )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_trigger",
            "read_context_entity",
            {"identifier": "trigger-key", "project": "my-project", "entity_id": "trigger-id"},
            {
                "identifier": "trigger-key",
                "entity_type": EntityTypes.TRIGGER.value,
                "project": "my-project",
                "entity_id": "trigger-id",
            },
        ),
        (
            "list_triggers",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "on-demand",
                "kind": "lifecycle",
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
                "task": "store://task",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.TRIGGER.value,
                "q": "query",
                "name": "on-demand",
                "kind": "lifecycle",
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
                "task": "store://task",
            },
        ),
        (
            "delete_trigger",
            "delete_context_entity",
            {"identifier": "trigger-key", "project": "my-project", "entity_id": "trigger-id"},
            {
                "identifier": "trigger-key",
                "entity_type": EntityTypes.TRIGGER.value,
                "project": "my-project",
                "entity_id": "trigger-id",
            },
        ),
    ],
)
def test_trigger_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Trigger)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(trigger_crud, function_name)(**kwargs)

    assert result == returned
    processor.assert_called_once_with(**expected_kwargs)


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_args"),
    [
        (
            "import_trigger",
            "import_context_entity",
            {"file": "trigger.yaml", "key": "trigger-key", "reset_id": True, "context": "project"},
            ("trigger.yaml", "trigger-key", True, "project"),
        ),
        (
            "load_trigger",
            "load_context_entity",
            {"file": "trigger.yaml", "context": "project"},
            ("trigger.yaml", "project"),
        ),
    ],
)
def test_trigger_import_and_load_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_args: tuple,
    monkeypatch,
) -> None:
    entity = Mock(spec=Trigger)
    processor = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(trigger_crud, function_name)(**kwargs)

    assert result is entity
    processor.assert_called_once_with(*expected_args)


def test_update_trigger_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert trigger_crud.update_trigger(entity) is entity
    update_entity.assert_called_once_with(entity)
