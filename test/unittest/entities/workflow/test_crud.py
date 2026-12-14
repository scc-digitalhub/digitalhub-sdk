# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.workflow.crud as workflow_crud
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities.workflow._base.entity import Workflow


def test_new_workflow_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Workflow)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = workflow_crud.new_workflow(
        project="my-project",
        name="pipeline",
        kind="kfp",
        uuid="workflow-id",
        version="1",
        description="A workflow",
        labels=["production"],
        embedded=True,
        code_src="pipeline.py",
        handler="pipeline",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="pipeline",
        kind="kfp",
        uuid="workflow-id",
        version="1",
        description="A workflow",
        labels=["production"],
        embedded=True,
        extensions=None,
        entity_type=EntityTypes.WORKFLOW.value,
        code_src="pipeline.py",
        handler="pipeline",
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_workflow",
            "read_context_entity",
            {"identifier": "workflow-key", "project": "my-project", "entity_id": "workflow-id"},
            {
                "identifier": "workflow-key",
                "entity_type": EntityTypes.WORKFLOW.value,
                "project": "my-project",
                "entity_id": "workflow-id",
            },
        ),
        (
            "get_workflow_versions",
            "read_context_entity_versions",
            {"identifier": "pipeline", "project": "my-project"},
            {"identifier": "pipeline", "entity_type": EntityTypes.WORKFLOW.value, "project": "my-project"},
        ),
        (
            "list_workflows",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "pipeline",
                "kind": "kfp",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.WORKFLOW.value,
                "q": "query",
                "name": "pipeline",
                "kind": "kfp",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "delete_workflow",
            "delete_context_entity",
            {
                "identifier": "pipeline",
                "project": "my-project",
                "entity_id": "workflow-id",
                "delete_all_versions": True,
                "cascade": False,
            },
            {
                "identifier": "pipeline",
                "entity_type": EntityTypes.WORKFLOW.value,
                "project": "my-project",
                "entity_id": "workflow-id",
                "delete_all_versions": True,
                "cascade": False,
            },
        ),
    ],
)
def test_workflow_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Workflow)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(workflow_crud, function_name)(**kwargs)

    assert result == returned
    processor.assert_called_once_with(**expected_kwargs)


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_args"),
    [
        (
            "import_workflow",
            "import_executable_entity",
            {"file": "workflow.yaml", "key": "workflow-key", "reset_id": True, "context": "project"},
            (Workflow, "workflow.yaml", "workflow-key", True, "project"),
        ),
        (
            "load_workflow",
            "load_executable_entity",
            {"file": "workflow.yaml", "context": "project"},
            (Workflow, "workflow.yaml", "project"),
        ),
    ],
)
def test_workflow_import_and_load_delegate_to_executable_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_args: tuple,
    monkeypatch,
) -> None:
    entity = Mock(spec=Workflow)
    processor = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityExecutableProcessor, processor_name, processor)

    result = getattr(workflow_crud, function_name)(**kwargs)

    assert result is entity
    processor.assert_called_once_with(*expected_args)


def test_update_workflow_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert workflow_crud.update_workflow(entity) is entity
    update_entity.assert_called_once_with(entity)
