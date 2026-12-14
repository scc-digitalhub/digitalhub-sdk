# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.function.crud as function_crud
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities.function._base.entity import Function


def test_new_function_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Function)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = function_crud.new_function(
        project="my-project",
        name="handler",
        kind="python",
        uuid="function-id",
        version="1",
        description="A function",
        labels=["production"],
        embedded=True,
        code_src="function.py",
        handler="handler",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="handler",
        kind="python",
        uuid="function-id",
        version="1",
        description="A function",
        labels=["production"],
        embedded=True,
        extensions=None,
        entity_type=EntityTypes.FUNCTION.value,
        code_src="function.py",
        handler="handler",
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_function",
            "read_context_entity",
            {"identifier": "function-key", "project": "my-project", "entity_id": "function-id"},
            {
                "identifier": "function-key",
                "entity_type": EntityTypes.FUNCTION.value,
                "project": "my-project",
                "entity_id": "function-id",
            },
        ),
        (
            "get_function_versions",
            "read_context_entity_versions",
            {"identifier": "handler", "project": "my-project"},
            {"identifier": "handler", "entity_type": EntityTypes.FUNCTION.value, "project": "my-project"},
        ),
        (
            "list_functions",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "handler",
                "kind": "python",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.FUNCTION.value,
                "q": "query",
                "name": "handler",
                "kind": "python",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "delete_function",
            "delete_context_entity",
            {
                "identifier": "handler",
                "project": "my-project",
                "entity_id": "function-id",
                "delete_all_versions": True,
                "cascade": False,
            },
            {
                "identifier": "handler",
                "entity_type": EntityTypes.FUNCTION.value,
                "project": "my-project",
                "entity_id": "function-id",
                "delete_all_versions": True,
                "cascade": False,
            },
        ),
    ],
)
def test_function_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Function)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(function_crud, function_name)(**kwargs)

    assert result == returned
    processor.assert_called_once_with(**expected_kwargs)


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_args"),
    [
        (
            "import_function",
            "import_executable_entity",
            {"file": "function.yaml", "key": "function-key", "reset_id": True, "context": "project"},
            (Function, "function.yaml", "function-key", True, "project"),
        ),
        (
            "load_function",
            "load_executable_entity",
            {"file": "function.yaml", "context": "project"},
            (Function, "function.yaml", "project"),
        ),
    ],
)
def test_function_import_and_load_delegate_to_executable_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_args: tuple,
    monkeypatch,
) -> None:
    entity = Mock(spec=Function)
    processor = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityExecutableProcessor, processor_name, processor)

    result = getattr(function_crud, function_name)(**kwargs)

    assert result is entity
    processor.assert_called_once_with(*expected_args)


def test_update_function_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert function_crud.update_function(entity) is entity
    update_entity.assert_called_once_with(entity)
