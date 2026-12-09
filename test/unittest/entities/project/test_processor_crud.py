# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.project._base.processor as base_crud_module
from digitalhub.entities.project._base.processor import ProjectProcessor
from digitalhub.entities.workflow._base.entity import Workflow


def test_delete_project_preserves_context_when_backend_delete_fails(monkeypatch) -> None:
    processor = ProjectProcessor()
    client = Mock()
    client.delete.side_effect = RuntimeError("delete failed")
    session = Mock()
    monkeypatch.setattr(base_crud_module, "get_session", Mock(return_value=session))
    monkeypatch.setattr(base_crud_module, "resolve_client", Mock(return_value=client))

    with pytest.raises(RuntimeError, match="delete failed"):
        processor.delete_project_entity("example")

    session.forget_project.assert_not_called()


def test_refresh_reads_the_project_and_updates_the_same_object() -> None:
    processor = ProjectProcessor()
    processor.read_project_entity = Mock(return_value="fresh")
    project = Mock(ENTITY_TYPE="project")
    project.name = "demo"

    assert processor.refresh_project_entity(project) is project

    processor.read_project_entity.assert_called_once_with("demo")
    project._update_attributes.assert_called_once_with("fresh")
    project.refresh.assert_not_called()


def test_create_project_entity_from_params_builds_the_project_and_creates_it(monkeypatch) -> None:
    processor = ProjectProcessor()
    processor.create_project_entity = Mock(return_value="stored-project")
    project = Mock(ENTITY_TYPE="project")
    build_from_params = Mock(return_value=project)
    monkeypatch.setattr(base_crud_module.entity_factory, "build_entity_from_params", build_from_params)

    assert processor.create_project_entity_from_params(name="demo", kind="project") == "stored-project"

    build_from_params.assert_called_once_with(name="demo", kind="project")
    processor.create_project_entity.assert_called_once_with(project)


def test_get_project_workflow_reads_the_workflow_by_name_or_key() -> None:
    crud_processor = Mock()
    crud_processor.read_context_entity.return_value = Mock(spec=Workflow)
    processor = ProjectProcessor(crud_processor)
    key = "store://demo/workflow/hera/train:train-id"

    assert processor.get_project_workflow("demo", "train") is crud_processor.read_context_entity.return_value
    processor.get_project_workflow("demo", key)

    assert [call.args[0] for call in crud_processor.read_context_entity.call_args_list] == ["train", key]
    crud_processor.read_context_entity.assert_called_with(key, entity_type="workflow", project="demo")


def test_get_project_workflow_reads_main_by_default() -> None:
    crud_processor = Mock()
    crud_processor.read_context_entity.return_value = Mock(spec=Workflow)
    processor = ProjectProcessor(crud_processor)

    processor.get_project_workflow("demo")

    crud_processor.read_context_entity.assert_called_once_with("main", entity_type="workflow", project="demo")
