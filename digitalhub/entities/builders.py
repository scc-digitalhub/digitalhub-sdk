# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities import crud_plugins as _crud_plugins
from digitalhub.entities._commons.enums import EntityKinds
from digitalhub.entities._mixin.generic.builder import GenericBuilder
from digitalhub.entities._mixin.generic.spec import GenericSpec
from digitalhub.entities._mixin.generic.status import GenericStatus
from digitalhub.entities._mixin.material.spec import MaterialSpec
from digitalhub.entities.artifact._base.definition import ArtifactDef
from digitalhub.entities.artifact.artifact.spec import ArtifactSpecArtifact
from digitalhub.entities.containerimage._base.definition import ContainerimageDef
from digitalhub.entities.containerimage._base.spec import ContainerimageSpec
from digitalhub.entities.dataitem._base.definition import DataitemDef
from digitalhub.entities.dataitem.croissant.entity import DataitemCroissant
from digitalhub.entities.dataitem.table.entity import DataitemTable
from digitalhub.entities.dataitem.table.spec import DataitemSpecTable
from digitalhub.entities.function._base.definition import FunctionDef
from digitalhub.entities.log._base.builder import LogLogBuilder
from digitalhub.entities.model._base.definition import ModelDef
from digitalhub.entities.model._base.spec import ModelSpec
from digitalhub.entities.project._base.builder import ProjectProjectBuilder
from digitalhub.entities.run._base.definition import RunDef
from digitalhub.entities.secret._base.definition import SecretDef
from digitalhub.entities.secret._base.spec import SecretSpec
from digitalhub.entities.task._base.definition import TaskDef
from digitalhub.entities.trigger._base.definition import TriggerDef
from digitalhub.entities.trigger.lifecycle.spec import TriggerSpecLifecycle
from digitalhub.entities.trigger.scheduler.spec import TriggerSpecScheduler
from digitalhub.entities.workflow._base.definition import WorkflowDef
from digitalhub.factory.plugins import EntityPlugin

crud_plugins = _crud_plugins

# Kinds made only of entity, spec and status: their builders are generated.
_definitions = (
    ArtifactDef(EntityKinds.ARTIFACT_ARTIFACT, ArtifactSpecArtifact),
    ContainerimageDef(EntityKinds.CONTAINERIMAGE_CONTAINERIMAGE, ContainerimageSpec),
    DataitemDef(EntityKinds.DATAITEM_CROISSANT, MaterialSpec, entity=DataitemCroissant),
    DataitemDef(EntityKinds.DATAITEM_DATAITEM, MaterialSpec),
    DataitemDef(EntityKinds.DATAITEM_TABLE, DataitemSpecTable, entity=DataitemTable),
    ModelDef(EntityKinds.MODEL_MODEL, ModelSpec),
    SecretDef(EntityKinds.SECRET_SECRET, SecretSpec),
    TriggerDef(EntityKinds.TRIGGER_LIFECYCLE, TriggerSpecLifecycle),
    TriggerDef(EntityKinds.TRIGGER_SCHEDULER, TriggerSpecScheduler),
)

entity_plugins: tuple[EntityPlugin, ...] = (
    *(definition.plugin() for definition in _definitions),
    # These builders carry their own logic.
    EntityPlugin(builder=LogLogBuilder),
    EntityPlugin(builder=ProjectProjectBuilder),
)

# Fallback for kinds without a builder, for example when their runtime is not
# installed: one builder per entity type, registered by type instead of by kind.
# The entity is the class of its type, so everything the backend does (wait,
# logs, runs of a function, download) keeps working; the spec and the status
# keep every field as it is.
_generic_definitions = tuple(
    definition(EntityKinds.GENERIC, GenericSpec, status=GenericStatus, mixins=(GenericBuilder,))
    for definition in (
        ArtifactDef,
        DataitemDef,
        ContainerimageDef,
        FunctionDef,
        ModelDef,
        RunDef,
        SecretDef,
        TaskDef,
        TriggerDef,
        WorkflowDef,
    )
)

generic_entity_builders: tuple = tuple(
    (definition.base.ENTITY_TYPE, definition.plugin().builder) for definition in _generic_definitions
)
