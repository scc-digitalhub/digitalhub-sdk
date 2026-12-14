# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.run.crud as run_crud
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities.run._base.entity import Run


def test_new_run_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Run)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = run_crud.new_run(
        project="my-project",
        kind="python+run",
        uuid="run-id",
        name="job-run",
        labels=["production"],
        task="store://task",
        action="execute",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        kind="python+run",
        uuid="run-id",
        name="job-run",
        labels=["production"],
        task="store://task",
        entity_type=EntityTypes.RUN.value,
        action="execute",
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_run",
            "read_context_entity",
            {"identifier": "run-id", "project": "my-project"},
            {
                "identifier": "run-id",
                "entity_type": EntityTypes.RUN.value,
                "project": "my-project",
                "entity_id": "run-id",
            },
        ),
        (
            "list_runs",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "job-run",
                "kind": "python+run",
                "user": "user",
                "state": "RUNNING",
                "created": "created",
                "updated": "updated",
                "function": "store://function",
                "workflow": "store://workflow",
                "task": "store://task",
                "action": "execute",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.RUN.value,
                "q": "query",
                "name": "job-run",
                "kind": "python+run",
                "user": "user",
                "state": "RUNNING",
                "created": "created",
                "updated": "updated",
                "function": "store://function",
                "workflow": "store://workflow",
                "task": "store://task",
                "action": "execute",
            },
        ),
        (
            "delete_run",
            "delete_context_entity",
            {"identifier": "run-id", "project": "my-project", "entity_id": "run-id"},
            {
                "identifier": "run-id",
                "entity_type": EntityTypes.RUN.value,
                "project": "my-project",
                "entity_id": "run-id",
                "unversioned": True,
            },
        ),
    ],
)
def test_run_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Run)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(run_crud, function_name)(**kwargs)

    assert result == returned
    processor.assert_called_once_with(**expected_kwargs)


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_args"),
    [
        (
            "import_run",
            "import_context_entity",
            {"file": "run.yaml", "key": "run-key", "reset_id": True, "context": "project"},
            ("run.yaml", "run-key", True, "project"),
        ),
        ("load_run", "load_context_entity", {"file": "run.yaml", "context": "project"}, ("run.yaml", "project")),
    ],
)
def test_run_import_and_load_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_args: tuple,
    monkeypatch,
) -> None:
    entity = Mock(spec=Run)
    processor = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(run_crud, function_name)(**kwargs)

    assert result is entity
    processor.assert_called_once_with(*expected_args)


def test_update_run_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert run_crud.update_run(entity) is entity
    update_entity.assert_called_once_with(entity)
