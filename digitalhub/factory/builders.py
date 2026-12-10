# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._mixin.runtime_entity.builder import KindAction, RuntimeEntityBuilder
from digitalhub.factory.plugins import CrudPlugin, EntityPlugin

if typing.TYPE_CHECKING:
    from enum import Enum

    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities._base.entity.spec import Spec
    from digitalhub.entities._base.entity.status import Status
    from digitalhub.runtimes.builder import RuntimeBuilder


@dataclass(frozen=True)
class BuilderDef:
    """
    The classes an entity kind is made of, from which its builder is generated.
    """

    kind: Enum
    entity: type[BaseEntity]
    spec: type[Spec]
    status: type[Status]
    base: type[EntityBuilder]
    mixins: tuple[type, ...] = ()
    shortcuts: tuple[CrudPlugin, ...] = ()

    def plugin(
        self,
        topology: tuple[type, ...] = (),
        runtime_builder: type[RuntimeBuilder] | str | None = None,
    ) -> EntityPlugin:
        """
        Generate the builder class and return the plugin that registers it.
        """

        class Builder(*self.mixins, self.base, *topology):  # ty: ignore[unsupported-base]
            ENTITY_KIND = self.kind.value
            ENTITY_CLASS = self.entity
            ENTITY_SPEC_CLASS = self.spec
            ENTITY_STATUS_CLASS = self.status

        return EntityPlugin(builder=Builder, shortcuts=self.shortcuts, runtime_builder=runtime_builder)


@dataclass(frozen=True)
class Action:
    """
    The task and the run of an executable action.
    """

    task: BuilderDef
    run: BuilderDef
    runtime_builder: type[RuntimeBuilder] | str | None = None


@dataclass(frozen=True)
class ExecFamily:
    """
    An executable (function or workflow) and its actions.

    Without ``runtime_builder``, its runs execute only in Core.
    """

    executable: BuilderDef
    actions: dict[Enum, Action]
    runtime_builder: type[RuntimeBuilder] | str | None = None

    def plugins(self) -> tuple[EntityPlugin, ...]:
        """
        Generate the builders of the executable, then of the task and the run of each action.

        They all inherit the same topology, which maps each action to its task and run kinds.
        """
        tasks = [KindAction(action.task.kind.value, name.value) for name, action in self.actions.items()]
        runs = [KindAction(action.run.kind.value, name.value) for name, action in self.actions.items()]

        class Topology(RuntimeEntityBuilder):
            EXECUTABLE_KIND = self.executable.kind.value
            TASKS_KINDS = tasks
            RUN_KINDS = runs

        plugins = [self.executable.plugin((Topology,), self.runtime_builder)]
        for action in self.actions.values():
            runtime_builder = action.runtime_builder or self.runtime_builder
            plugins.append(action.task.plugin((Topology,), runtime_builder))
            plugins.append(action.run.plugin((Topology,), runtime_builder))
        return tuple(plugins)
