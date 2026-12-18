# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from enum import Enum
from typing import ClassVar

import pytest

from digitalhub.entities._commons.enums import EntityKinds
from digitalhub.entities._mixin.material.status import MaterialStatus
from digitalhub.entities._mixin.runtime_entity.builder import KindAction, RuntimeEntityBuilder
from digitalhub.entities.artifact._base.builder import ArtifactBuilder
from digitalhub.entities.artifact._base.definition import ArtifactDef
from digitalhub.entities.artifact._base.entity import Artifact
from digitalhub.entities.containerimage._base.builder import ContainerimageBuilder
from digitalhub.entities.containerimage._base.definition import ContainerimageDef
from digitalhub.entities.containerimage._base.entity import Containerimage
from digitalhub.entities.containerimage._base.status import ContainerimageStatus
from digitalhub.entities.dataitem._base.builder import DataitemBuilder
from digitalhub.entities.dataitem._base.definition import DataitemDef
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.dataitem._base.status import DataitemStatus
from digitalhub.entities.dataitem.table.entity import DataitemTable
from digitalhub.entities.dataitem.table.spec import DataitemSpecTable
from digitalhub.entities.secret._base.builder import SecretBuilder
from digitalhub.entities.secret._base.definition import SecretDef
from digitalhub.entities.secret._base.entity import Secret
from digitalhub.entities.trigger._base.builder import TriggerBuilder
from digitalhub.entities.trigger._base.definition import TriggerDef
from digitalhub.entities.trigger._base.entity import Trigger
from digitalhub.factory.registry import registry
from digitalhub.plugins import (
    Action,
    BuilderDef,
    CrudPlugin,
    ExecFamily,
    Function,
    FunctionBuilder,
    FunctionDef,
    Model,
    ModelBuilder,
    ModelDef,
    ModelSpec,
    ModelStatus,
    Run,
    RunBuilder,
    RunDef,
    RunSpecFunction,
    RunStatus,
    SourceBuilderMixin,
    Spec,
    Status,
    Task,
    TaskBuilder,
    TaskDef,
    TaskSpecFunction,
    Workflow,
    WorkflowBuilder,
    WorkflowDef,
)


def _table() -> BuilderDef:
    return BuilderDef(
        EntityKinds.DATAITEM_TABLE, DataitemTable, DataitemSpecTable, DataitemStatus, base=DataitemBuilder
    )


class FakeKinds(Enum):
    FUNCTION = "fake"
    TASK_JOB = "fake+job"
    RUN_JOB = "fake+job:run"
    TASK_BUILD = "fake+build"
    RUN_BUILD = "fake+build:run"


class FakeActions(Enum):
    JOB = "job"
    BUILD = "build"


def new_function_fake() -> None:
    """Shortcut of the fake family."""


def _action(task: FakeKinds, run: FakeKinds) -> Action:
    return Action(
        task=TaskDef(task, TaskSpecFunction),
        run=RunDef(run, RunSpecFunction),
    )


def _fake_family() -> ExecFamily:
    return ExecFamily(
        executable=FunctionDef(
            FakeKinds.FUNCTION,
            Spec,
            mixins=(SourceBuilderMixin,),
            shortcuts=(CrudPlugin(new_function_fake),),
        ),
        actions={
            FakeActions.JOB: _action(FakeKinds.TASK_JOB, FakeKinds.RUN_JOB),
            FakeActions.BUILD: _action(FakeKinds.TASK_BUILD, FakeKinds.RUN_BUILD),
        },
        runtime_builder="fake_runtime.runtimes:Builder",
    )


def test_builder_def_generates_a_builder_with_its_classes() -> None:
    builder = _table().plugin().builder

    assert builder.__module__ == "digitalhub.entities._base.entity.definition"
    assert builder.__bases__ == (DataitemBuilder,)
    assert builder.ENTITY_TYPE == "dataitem"
    assert builder.ENTITY_KIND == "table"
    assert builder.ENTITY_CLASS is DataitemTable
    assert builder.ENTITY_SPEC_CLASS is DataitemSpecTable
    assert builder.ENTITY_STATUS_CLASS is DataitemStatus


def test_builder_def_gives_the_builder_the_uri_schemes_of_its_kind() -> None:
    declaration = BuilderDef(
        EntityKinds.DATAITEM_TABLE,
        DataitemTable,
        DataitemSpecTable,
        DataitemStatus,
        base=DataitemBuilder,
        schemes=("ollama",),
    )

    assert declaration.plugin().builder.ENTITY_SCHEMES == ("ollama",)


def test_kinds_declare_no_uri_schemes_by_default() -> None:
    assert _table().plugin().builder.ENTITY_SCHEMES == ()
    assert registry.get_entity_builder(EntityKinds.ARTIFACT_ARTIFACT.value).ENTITY_SCHEMES == ()
    assert registry.get_entity_builder("not-installed", entity_type="model").ENTITY_SCHEMES == ()


@pytest.mark.parametrize(
    ("declaration", "entity", "status", "base"),
    [
        (FunctionDef(FakeKinds.FUNCTION, Spec), Function, Status, FunctionBuilder),
        (WorkflowDef(FakeKinds.FUNCTION, Spec), Workflow, Status, WorkflowBuilder),
        (TaskDef(FakeKinds.TASK_JOB, TaskSpecFunction), Task, Status, TaskBuilder),
        (RunDef(FakeKinds.RUN_JOB, RunSpecFunction), Run, RunStatus, RunBuilder),
        (ModelDef(FakeKinds.FUNCTION, ModelSpec), Model, ModelStatus, ModelBuilder),
        (ArtifactDef(FakeKinds.FUNCTION, Spec), Artifact, MaterialStatus, ArtifactBuilder),
        (DataitemDef(FakeKinds.FUNCTION, Spec), Dataitem, DataitemStatus, DataitemBuilder),
        (ContainerimageDef(FakeKinds.FUNCTION, Spec), Containerimage, ContainerimageStatus, ContainerimageBuilder),
        (SecretDef(FakeKinds.FUNCTION, Spec), Secret, Status, SecretBuilder),
        (TriggerDef(FakeKinds.FUNCTION, Spec), Trigger, Status, TriggerBuilder),
    ],
)
def test_declarations_default_to_the_core_classes(declaration, entity, status, base) -> None:
    assert (declaration.entity, declaration.status, declaration.base) == (entity, status, base)


def test_declarations_take_only_kind_and_spec_by_position() -> None:
    with pytest.raises(TypeError, match="positional"):
        RunDef(FakeKinds.RUN_JOB, RunSpecFunction, Run)  # ty: ignore[too-many-positional-arguments]


def test_generated_builder_builds_entities() -> None:
    builder = _table().plugin().builder()

    table = builder.build(project="project", name="table", kind="table", path="s3://bucket/table.parquet")

    assert isinstance(table, DataitemTable)
    assert isinstance(table.spec, DataitemSpecTable)
    assert isinstance(table.status, DataitemStatus)


def test_core_kinds_are_registered_through_generated_builders() -> None:
    builder = registry.get_entity_builder(EntityKinds.DATAITEM_TABLE.value)

    assert type(builder).__module__ == "digitalhub.entities._base.entity.definition"
    assert builder.ENTITY_CLASS is DataitemTable


def test_exec_family_plugins_are_the_executable_then_task_and_run_of_each_action() -> None:
    plugins = _fake_family().plugins()

    assert [plugin.kind for plugin in plugins] == ["fake", "fake+job", "fake+job:run", "fake+build", "fake+build:run"]
    assert {plugin.runtime_builder for plugin in plugins} == {"fake_runtime.runtimes:Builder"}
    assert [shortcut.name for shortcut in plugins[0].shortcuts] == ["new_function_fake"]
    assert all(plugin.shortcuts == () for plugin in plugins[1:])


def test_exec_family_without_runtime_registers_no_runtime_builder() -> None:
    family = _fake_family()
    plugins = ExecFamily(family.executable, family.actions).plugins()

    assert {plugin.runtime_builder for plugin in plugins} == {None}


def test_exec_family_builders_share_one_topology() -> None:
    executable, task, run, *_ = (plugin.builder for plugin in _fake_family().plugins())
    topology = executable.__bases__[-1]

    assert topology.__bases__ == (RuntimeEntityBuilder,)
    assert topology.__module__ == "digitalhub.entities._mixin.runtime_entity.definition"
    assert executable.__module__ == "digitalhub.entities._base.entity.definition"
    assert executable.__bases__ == (SourceBuilderMixin, FunctionBuilder, topology)
    assert task.__bases__ == (TaskBuilder, topology)
    assert run.__bases__ == (RunBuilder, topology)


def test_exec_family_topology_matches_a_handwritten_one() -> None:
    class Handwritten(RuntimeEntityBuilder):
        EXECUTABLE_KIND = "fake"
        TASKS_KINDS: ClassVar[list[KindAction]] = [KindAction("fake+job", "job"), KindAction("fake+build", "build")]
        RUN_KINDS: ClassVar[list[KindAction]] = [
            KindAction("fake+job:run", "job"),
            KindAction("fake+build:run", "build"),
        ]

    expected = Handwritten()
    generated = _fake_family().plugins()[0].builder()

    assert generated.get_executable_kind() == expected.get_executable_kind()
    assert generated.get_all_kinds() == expected.get_all_kinds()
    assert generated.TASKS_KINDS == expected.TASKS_KINDS
    for action in (task.action for task in expected.TASKS_KINDS):
        assert generated.get_task_kind_from_action(action) == expected.get_task_kind_from_action(action)
        assert generated.get_run_kind_from_action(action) == expected.get_run_kind_from_action(action)
        task_kind = expected.get_task_kind_from_action(action)
        assert generated.get_action_from_task_kind(task_kind) == action


def test_action_runtime_builder_replaces_the_family_one_for_its_task_and_run() -> None:
    family = _fake_family()
    actions = dict(family.actions)
    actions[FakeActions.BUILD] = Action(
        task=actions[FakeActions.BUILD].task,
        run=actions[FakeActions.BUILD].run,
        runtime_builder="fake_runtime.runtimes:BuildBuilder",
    )
    plugins = ExecFamily(family.executable, actions, family.runtime_builder).plugins()

    assert {plugin.kind: plugin.runtime_builder for plugin in plugins} == {
        "fake": "fake_runtime.runtimes:Builder",
        "fake+job": "fake_runtime.runtimes:Builder",
        "fake+job:run": "fake_runtime.runtimes:Builder",
        "fake+build": "fake_runtime.runtimes:BuildBuilder",
        "fake+build:run": "fake_runtime.runtimes:BuildBuilder",
    }
