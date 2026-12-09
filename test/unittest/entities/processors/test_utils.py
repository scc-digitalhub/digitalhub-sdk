# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import pytest

import digitalhub.entities._processors.utils as processor_utils
from digitalhub.utils.exceptions import EntityError


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (
            "store://project/function/python/pipeline:function-id",
            ("project", "function", "pipeline", "function-id"),
        ),
        ("store://project/task/python+job/task-id", ("project", "task", None, "task-id")),
        ("store://project/function/python/pipeline", ("project", "function", "pipeline", None)),
        (
            "store://project/function/python/pipeline:id:revision",
            ("project", "function", "pipeline", "id:revision"),
        ),
        ("store://project/log/log/log-id", ("project", "log", None, "log-id")),
    ],
)
def test_resolve_identifier_reads_the_key(key: str, expected: tuple) -> None:
    assert processor_utils.resolve_identifier(key) == expected


def test_resolve_identifier_uses_explicit_components_for_simple_identifier() -> None:
    assert processor_utils.resolve_identifier(
        "pipeline",
        project="project",
        entity_type="function",
        entity_id="function-id",
    ) == ("project", "function", "pipeline", "function-id")


def test_resolve_identifier_requires_project_for_simple_identifier() -> None:
    with pytest.raises(EntityError, match="Specify project if you do not specify entity key"):
        processor_utils.resolve_identifier("pipeline", entity_type="function")


def test_resolve_identifier_requires_entity_type_for_simple_identifier() -> None:
    with pytest.raises(ValueError, match="Project and entity type must be specified"):
        processor_utils.resolve_identifier("pipeline", project="project")


@pytest.mark.parametrize(
    ("project", "entity_type", "message"),
    [
        ("other-project", "function", "belongs to project 'key-project', not 'other-project'"),
        ("key-project", "workflow", "is of type 'function', not 'workflow'"),
    ],
)
def test_resolve_identifier_rejects_a_key_that_contradicts_the_arguments(
    project: str, entity_type: str, message: str
) -> None:
    # The key used to win silently: delete_workflow(<key of a function>) deleted the function.
    with pytest.raises(ValueError, match=message):
        processor_utils.resolve_identifier(
            "store://key-project/function/python/pipeline:function-id",
            project=project,
            entity_type=entity_type,
        )


def test_resolve_identifier_accepts_arguments_that_match_the_key() -> None:
    assert processor_utils.resolve_identifier(
        "store://key-project/function/python/pipeline:function-id",
        project="key-project",
        entity_type="function",
    ) == ("key-project", "function", "pipeline", "function-id")
