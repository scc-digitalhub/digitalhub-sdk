# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.runtime_entity.builder import RuntimeEntityBuilder
from digitalhub.entities._mixin.versioned.builder import VersionedBuilder
from digitalhub.entities.workflow._base.entity import Workflow


class WorkflowBuilder(VersionedBuilder[Workflow], RuntimeEntityBuilder):
    """
    Workflow builder.
    """

    ENTITY_TYPE = EntityTypes.WORKFLOW.value
