# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities.task._base.builder import TaskBuilder
from digitalhub.entities.task._base.entity import Task

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity


@dataclass(frozen=True, kw_only=True)
class TaskDef(BuilderDef):
    """A task kind: the core classes unless given."""

    entity: type[BaseEntity] = Task
    status: type[Status] = Status
    base: type[EntityBuilder] = TaskBuilder
