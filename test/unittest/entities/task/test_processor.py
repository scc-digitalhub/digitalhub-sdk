# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._processors.context.crud as crud_module
import digitalhub.entities.task._base.processor as task_processor_module
from digitalhub.entities.run._base.entity import Run
from digitalhub.entities.task._base.processor import TaskProcessor
from digitalhub.factory.entity import entity_factory
from digitalhub.utils.exceptions import BuilderError


def _context(name: str = "project") -> SimpleNamespace:
    return SimpleNamespace(name=name)


def _executable() -> Mock:
    executable = Mock()
    executable.ENTITY_TYPE = "function"
    executable.name = "function"
    executable.project = "project"
    executable.to_dict.return_value = {"kind": "function"}
    return executable


def test_build_run_adds_executable_reference(monkeypatch) -> None:
    crud_processor = Mock()
    crud_processor.build_context_entity_from_params.return_value.local_execution.return_value = False
    processor = TaskProcessor(crud_processor)
    task = SimpleNamespace(
        kind="python+job",
        project="project",
        spec=SimpleNamespace(function="python://project/fn:fn-id"),
        _get_task_string=Mock(return_value="task-ref"),
    )
    monkeypatch.setattr(
        task_processor_module.entity_factory, "get_executable_kind", Mock(return_value="python-function")
    )
    monkeypatch.setattr(
        task_processor_module.entity_factory, "get_entity_type_from_kind", Mock(return_value="function")
    )

    result = processor.build_run(task, "python+run", save=False, labels=["run"])

    assert result is crud_processor.build_context_entity_from_params.return_value
    crud_processor.build_context_entity_from_params.assert_called_once_with(
        project="project",
        task="task-ref",
        kind="python+run",
        entity_type="run",
        function="python://project/fn:fn-id",
        labels=["run"],
    )
    crud_processor.create_context_entity.assert_not_called()


def _custom_kinds(monkeypatch) -> None:
    """Let the kinds of a ``custom`` function resolve without a runtime installed."""
    types = {"custom": "function", "custom+job": "task", "custom+run": "run"}

    def entity_type(kind: str) -> str:
        if kind not in types:
            raise BuilderError(kind)
        return types[kind]

    monkeypatch.setattr(entity_factory, "get_executable_kind", Mock(return_value="custom"))
    monkeypatch.setattr(entity_factory, "get_entity_type_from_kind", entity_type)


@pytest.mark.parametrize("save", [True, False])
def test_a_run_of_a_task_is_related_to_its_function(monkeypatch, save: bool) -> None:
    _custom_kinds(monkeypatch)
    client = Mock()
    client.post.side_effect = lambda path, payload: payload
    monkeypatch.setattr(crud_module, "resolve_client", Mock(return_value=client))
    task = entity_factory.build_entity_from_dict(
        {
            "project": "project",
            "kind": "custom+job",
            "id": "task-id",
            "metadata": {"project": "project"},
            "spec": {"function": "custom://project/fn:fn-id"},
            "status": {"state": "READY"},
        },
        entity_type="task",
    )

    run = TaskProcessor().build_run(task, "custom+run", save=save)

    run_of = [{"type": "run_of", "dest": "store://project/function/custom/fn:fn-id"}]
    assert run.metadata.relationships == run_of
    if save:
        assert client.post.call_args.kwargs["payload"]["metadata"]["relationships"] == run_of
    else:
        client.post.assert_not_called()


def _custom_task() -> object:
    return entity_factory.build_entity_from_dict(
        {
            "project": "project",
            "kind": "custom+job",
            "id": "task-id",
            "metadata": {"project": "project"},
            "spec": {"function": "custom://project/fn:fn-id", "node": "task", "cpu": "1"},
            "status": {"state": "READY"},
        },
        entity_type="task",
    )


def _custom_function() -> dict:
    return {
        "project": "project",
        "kind": "custom",
        "name": "fn",
        "id": "fn-id",
        "key": "store://project/function/custom/fn:fn-id",
        "metadata": {"project": "project"},
        "spec": {"source": {"handler": "main"}, "image": "function-image"},
        "status": {"state": "CREATED"},
    }


def _local_runs(monkeypatch) -> None:
    """Let the generic run of a ``custom`` function execute locally, as runtime runs do."""
    monkeypatch.setattr(Run, "local_execution", lambda self: self.spec.to_dict().get("local_execution", False))


def test_a_local_run_is_created_with_the_spec_of_its_function_and_task(monkeypatch) -> None:
    _custom_kinds(monkeypatch)
    _local_runs(monkeypatch)
    client = Mock()
    client.post.side_effect = lambda path, payload: payload
    monkeypatch.setattr(crud_module, "resolve_client", Mock(return_value=client))
    function = entity_factory.build_entity_from_dict(_custom_function(), entity_type="function")

    run = TaskProcessor().build_run(
        _custom_task(),
        "custom+run",
        executable=function,
        local_execution=True,
        node="run",
        image="run-image",
    )

    spec = client.post.call_args.kwargs["payload"]["spec"]
    assert spec == {
        "function": "custom://project/fn:fn-id",
        "task": "custom+job://project/task-id",
        "node": "run",
        "cpu": "1",
        "local_execution": True,
        "source": {"handler": "main"},
        "image": "function-image",
    }
    assert run.spec.to_dict() == spec
    client.get.assert_not_called()


def test_task_run_reads_the_function_of_a_local_run(monkeypatch) -> None:
    _custom_kinds(monkeypatch)
    _local_runs(monkeypatch)
    client = Mock()
    client.get.return_value = _custom_function()
    monkeypatch.setattr(crud_module, "resolve_client", Mock(return_value=client))

    run = TaskProcessor().build_run(_custom_task(), "custom+run", save=False, local_execution=True)

    client.get.assert_called_once_with("/api/v1/-/project/functions/fn-id")
    assert run.spec.to_dict()["source"] == {"handler": "main"}
    assert run.spec.to_dict()["cpu"] == "1"


def test_a_remote_run_keeps_its_own_spec(monkeypatch) -> None:
    _custom_kinds(monkeypatch)
    client = Mock()
    monkeypatch.setattr(crud_module, "resolve_client", Mock(return_value=client))

    run = TaskProcessor().build_run(_custom_task(), "custom+run", save=False, node="run")

    client.get.assert_not_called()
    assert run.spec.to_dict() == {
        "function": "custom://project/fn:fn-id",
        "task": "custom+job://project/task-id",
        "node": "run",
    }
