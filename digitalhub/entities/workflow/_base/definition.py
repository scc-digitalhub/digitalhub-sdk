# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from dataclasses import dataclass

from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities.workflow._base.builder import WorkflowBuilder
from digitalhub.entities.workflow._base.entity import Workflow

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.entities._base.entity.entity import BaseEntity


@dataclass(frozen=True, kw_only=True)
class WorkflowDef(BuilderDef):
    """A workflow kind: the core classes unless given."""

    entity: type[BaseEntity] = Workflow
    status: type[Status] = Status
    base: type[EntityBuilder] = WorkflowBuilder
