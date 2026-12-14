# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._processors.context.crud as crud_module
import digitalhub.entities.task._base.processor as task_processor_module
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
