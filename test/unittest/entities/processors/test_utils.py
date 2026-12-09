# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities._processors.utils as processor_utils
from digitalhub.utils.exceptions import EntityError


@pytest.fixture
def get_context(monkeypatch) -> Mock:
    get_context = Mock(side_effect=lambda project: f"context:{project}")
    monkeypatch.setattr(processor_utils, "get_context", get_context)
    return get_context


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (
            "store://project/function/python/pipeline:function-id",
            ("context:project", "function", "pipeline", "function-id"),
        ),
        ("store://project/task/python+job/task-id", ("context:project", "task", None, "task-id")),
        ("store://project/function/python/pipeline", ("context:project", "function", "pipeline", None)),
        (
            "store://project/function/python/pipeline:id:revision",
            ("context:project", "function", "pipeline", "id:revision"),
        ),
        ("store://project/log/log/log-id", ("context:project", "log", None, "log-id")),
    ],
)
def test_resolve_identifier_reads_the_key(key: str, expected: tuple, get_context) -> None:
    assert processor_utils.resolve_identifier(key) == expected


def test_resolve_identifier_uses_explicit_components_for_simple_identifier(get_context) -> None:
    assert processor_utils.resolve_identifier(
        "pipeline",
        project="project",
        entity_type="function",
        entity_id="function-id",
    ) == ("context:project", "function", "pipeline", "function-id")


def test_resolve_identifier_requires_project_for_simple_identifier(get_context) -> None:
    with pytest.raises(EntityError, match="Specify project if you do not specify entity key"):
        processor_utils.resolve_identifier("pipeline", entity_type="function")
    get_context.assert_not_called()


def test_resolve_identifier_requires_entity_type_for_simple_identifier(get_context) -> None:
    with pytest.raises(ValueError, match="Project and entity type must be specified"):
        processor_utils.resolve_identifier("pipeline", project="project")
    get_context.assert_not_called()


@pytest.mark.parametrize(
    ("project", "entity_type", "message"),
    [
        ("other-project", "function", "belongs to project 'key-project', not 'other-project'"),
        ("key-project", "workflow", "is of type 'function', not 'workflow'"),
    ],
)
def test_resolve_identifier_rejects_a_key_that_contradicts_the_arguments(
    project: str, entity_type: str, message: str, get_context
) -> None:
    # The key used to win silently: delete_workflow(<key of a function>) deleted the function.
    with pytest.raises(ValueError, match=message):
        processor_utils.resolve_identifier(
            "store://key-project/function/python/pipeline:function-id",
            project=project,
            entity_type=entity_type,
        )
    get_context.assert_not_called()


def test_resolve_identifier_accepts_arguments_that_match_the_key(get_context) -> None:
    assert processor_utils.resolve_identifier(
        "store://key-project/function/python/pipeline:function-id",
        project="key-project",
        entity_type="function",
    ) == ("context:key-project", "function", "pipeline", "function-id")
