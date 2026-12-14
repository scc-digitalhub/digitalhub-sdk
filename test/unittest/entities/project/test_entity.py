# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import inspect
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

import digitalhub.entities._processors.context.crud as crud_module
from digitalhub.entities.artifact import crud as artifact_crud
from digitalhub.entities.artifact.artifact import crud as artifact_kind_crud
from digitalhub.entities.project._base.entity import Project
from digitalhub.entities.project._base.processor import ProjectProcessor


def _project_for_shortcuts(name: str = "project") -> Project:
    project = object.__new__(Project)
    object.__setattr__(project, "name", name)
    object.__setattr__(project, "refresh", Mock())
    return project


def test_project_resolves_artifact_crud_plugins_dynamically() -> None:
    project = _project_for_shortcuts()

    log_artifact = project.log_artifact
    get_artifact = project.get_artifact
    load_artifact = project.load_artifact
    import_artifact = project.import_artifact

    assert log_artifact.__wrapped__ is artifact_kind_crud.log_artifact
    assert get_artifact.__wrapped__ is artifact_crud.get_artifact
    assert load_artifact.__wrapped__ is artifact_crud.load_artifact
    assert import_artifact.__wrapped__ is artifact_crud.import_artifact
    assert "project" not in inspect.signature(log_artifact).parameters
    assert "project" not in inspect.signature(get_artifact).parameters
    assert "context" not in inspect.signature(import_artifact).parameters
    assert "context" not in inspect.signature(load_artifact).parameters
    assert "file" in inspect.signature(load_artifact).parameters


@pytest.mark.parametrize(
    ("property_name", "shortcut_name"),
    [
        ("functions", "list_functions"),
        ("workflows", "list_workflows"),
        ("artifacts", "list_artifacts"),
        ("dataitems", "list_dataitems"),
        ("models", "list_models"),
    ],
)
def test_project_entity_properties_use_dynamic_list_shortcuts(property_name: str, shortcut_name: str) -> None:
    project = object.__new__(Project)
    listed = object()
    shortcut = Mock(return_value=listed)
    object.__setattr__(project, shortcut_name, shortcut)

    assert getattr(project, property_name) is listed
    shortcut.assert_called_once_with()


@pytest.mark.parametrize(
    ("call", "processor_method"),
    [
        (lambda project: project.save(), "create_project_entity"),
        (lambda project: project.save(update=True), "update_project_entity"),
        (lambda project: project.update(), "update_project_entity"),
        (lambda project: project.refresh(), "refresh_project_entity"),
    ],
)
def test_persistence_delegates_to_the_project_processor(monkeypatch, call, processor_method) -> None:
    project = object.__new__(Project)
    method = Mock(side_effect=lambda project: project)
    monkeypatch.setattr(ProjectProcessor, processor_method, method)

    assert call(project) is project

    method.assert_called_once_with(project)


def test_search_entity_delegates_to_search_processor(monkeypatch) -> None:
    project = object.__new__(Project)
    project.name = "project"
    search = Mock(return_value=([], []))
    monkeypatch.setattr(ProjectProcessor, "search_entity", search)

    result = project.search_entity(
        query="query",
        entity_types=["artifacts"],
        name="artifact",
        kind="artifact",
        created="created",
        updated="updated",
        description="description",
        labels=["label"],
        custom="value",
    )

    assert result == ([], [])
    search.assert_called_once_with(
        "project",
        query="query",
        entity_types=["artifacts"],
        name="artifact",
        kind="artifact",
        created="created",
        updated="updated",
        description="description",
        labels=["label"],
        custom="value",
    )


def test_run_runs_the_workflow_the_processor_finds(monkeypatch) -> None:
    project = object.__new__(Project)
    project.name = "demo"
    workflow = Mock()
    workflow.run.return_value = "run"
    get_workflow = Mock(return_value=workflow)
    monkeypatch.setattr(ProjectProcessor, "get_project_workflow", get_workflow)

    assert project.run(workflow="main", action="pipeline", parameter="value") == "run"

    get_workflow.assert_called_once_with("demo", "main")
    workflow.run.assert_called_once_with(action="pipeline", parameter="value")


def test_export_delegates_to_the_project_processor(monkeypatch) -> None:
    project = object.__new__(Project)
    export = Mock(return_value="projects-project.yaml")
    monkeypatch.setattr(ProjectProcessor, "export_project_entity", export)

    assert project.export() == "projects-project.yaml"

    export.assert_called_once_with(project)


def _echo_client(monkeypatch) -> Mock:
    """Replace the client of the entity requests with one that stores what it receives."""
    client = Mock()
    client.put.side_effect = lambda path, payload: payload
    monkeypatch.setattr(crud_module, "resolve_client", Mock(return_value=client))
    return client


def _entity(entity_type: str, kind: str, entity_id: str, spec: dict, name: str | None = None) -> dict:
    """An entity of project ``a`` as an export writes it."""
    identity = f"{name}:{entity_id}" if name is not None else entity_id
    return {
        "project": "a",
        "kind": kind,
        "name": name or entity_id,
        "id": entity_id,
        "key": f"store://a/{entity_type}/{kind}/{identity}",
        "metadata": {"project": "a"},
        "spec": spec,
        "status": {"state": "READY"},
    }


def test_a_project_loads_an_entity_of_another_project_into_itself(monkeypatch, tmp_path: Path) -> None:
    client = _echo_client(monkeypatch)
    file = tmp_path / "artifact.yaml"
    file.write_text(yaml.safe_dump(_entity("artifact", "artifact", "artifact-id", {"path": "s3://b/f.csv"}, "data")))

    artifact = _project_for_shortcuts("b").load_artifact(str(file))

    assert client.put.call_args.args == ("/api/v1/-/b/artifacts/artifact-id",)
    assert client.put.call_args.kwargs["payload"]["project"] == "b"
    assert artifact.key == "store://b/artifact/artifact/data:artifact-id"
    assert artifact.status.state == "READY"


def test_a_project_loads_a_function_of_another_project_with_its_tasks(monkeypatch, tmp_path: Path) -> None:
    client = _echo_client(monkeypatch)
    function = _entity("function", "custom", "fn-id", {}, "fn")
    task = _entity("task", "custom+job", "task-id", {"function": "custom://a/fn:fn-id"})
    file = tmp_path / "function.yaml"
    file.write_text(yaml.safe_dump_all([function, task]))

    _project_for_shortcuts("b").load_function(str(file))

    function_put, task_put = client.put.call_args_list
    assert function_put.args == ("/api/v1/-/b/functions/fn-id",)
    assert task_put.args == ("/api/v1/-/b/tasks/task-id",)
    assert task_put.kwargs["payload"]["spec"]["function"] == "custom://b/fn:fn-id"
