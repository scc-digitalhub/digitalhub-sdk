# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

"""
Interface between the core SDK and runtime packages.

Runtimes import the base classes, mixins and helpers they use from this module,
and the user API from ``digitalhub``, instead of the modules that define them, so
the core can move its internals without breaking them. A runtime registers its kinds by exposing
a tuple of ``EntityPlugin`` through an entry point in the ``digitalhub.runtimes``
group of its ``pyproject.toml``::

    [project.entry-points."digitalhub.runtimes"]
    python = "digitalhub_runtime_python:entity_plugins"
"""

from __future__ import annotations

from digitalhub.context.api import get_context
from digitalhub.entities._base._base.section import SectionModel
from digitalhub.entities._base.context.entity import ContextEntity
from digitalhub.entities._base.entity.definition import BuilderDef
from digitalhub.entities._base.entity.spec import Spec
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes, Relationship, State
from digitalhub.entities._commons.keys import EntityKey, EntityRef
from digitalhub.entities._constructors.spec import build_spec
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._frameworks.k8s.models import CorePort, CorePullPolicy, CoreServiceType
from digitalhub.entities._mixin.executable.build import ExecutableBuildMixin
from digitalhub.entities._mixin.executable.enums import ExecutableActions
from digitalhub.entities._mixin.execution.spec import BuildSpecMixin, ServeSpecMixin
from digitalhub.entities._mixin.material.spec import MaterialSpec
from digitalhub.entities._mixin.runtime_entity.definition import Action, ExecFamily
from digitalhub.entities._mixin.source.builder import SourceBuilderMixin
from digitalhub.entities._mixin.source.entity import SourceEntityMixin
from digitalhub.entities._mixin.source.models import HandlerSourceCode, SourceCode
from digitalhub.entities._mixin.source.requirements import parse_requirements
from digitalhub.entities._mixin.source.source import fetch_source
from digitalhub.entities.artifact._base.entity import Artifact
from digitalhub.entities.dataitem._base.crud import new_dataitem
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.dataitem.table.entity import DataitemTable
from digitalhub.entities.function._base.builder import FunctionBuilder
from digitalhub.entities.function._base.definition import FunctionDef
from digitalhub.entities.function._base.entity import Function
from digitalhub.entities.model._base.builder import ModelBuilder
from digitalhub.entities.model._base.crud import log_base_model, register_base_model
from digitalhub.entities.model._base.definition import ModelDef
from digitalhub.entities.model._base.entity import Model
from digitalhub.entities.model._base.spec import ModelSpec
from digitalhub.entities.model._base.status import ModelStatus
from digitalhub.entities.project._base.entity import Project
from digitalhub.entities.run._base.builder import RunBuilder
from digitalhub.entities.run._base.definition import RunDef
from digitalhub.entities.run._base.entity import (
    BuildRun,
    BuildRunMixin,
    EntityIORunMixin,
    LocalExecutionRunMixin,
    ResultsRunMixin,
    Run,
    ServeRun,
    ServeRunMixin,
)
from digitalhub.entities.run._base.spec import LocalExecutionSpecMixin, RunSpecFunction, RunSpecWorkflow
from digitalhub.entities.run._base.status import RunStatus, RunStatusWorkflow, WorkflowStep
from digitalhub.entities.task._base.builder import TaskBuilder
from digitalhub.entities.task._base.definition import TaskDef
from digitalhub.entities.task._base.entity import Task
from digitalhub.entities.task._base.spec import TaskSpecFunction, TaskSpecWorkflow
from digitalhub.entities.workflow._base.builder import WorkflowBuilder
from digitalhub.entities.workflow._base.definition import WorkflowDef
from digitalhub.entities.workflow._base.entity import Workflow
from digitalhub.factory.entity import entity_factory
from digitalhub.factory.plugins import CrudPlugin, EntityPlugin
from digitalhub.runtimes._base import Runtime
from digitalhub.runtimes.builder import RuntimeBuilder
from digitalhub.runtimes.enums import RuntimeEnvVar
from digitalhub.stores.api import get_credentials_and_config
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialsVars
from digitalhub.stores.data.api import get_store
from digitalhub.stores.readers.data.api import get_supported_dataframes
from digitalhub.utils.data_utils import build_preview, check_preview_size
from digitalhub.utils.exceptions import EntityError, EntityNotExistsError
from digitalhub.utils.file_utils import eval_py_type, eval_text_type, eval_zip_type, get_file_mime_type
from digitalhub.utils.generic_utils import (
    decode_base64_string,
    encode_source,
    encode_string,
    import_function,
    read_source,
)
from digitalhub.utils.git_utils import clone_repository
from digitalhub.utils.io_utils import write_text
from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.types import SourcesOrListOfSources
from digitalhub.utils.uri_utils import has_git_scheme, has_local_scheme
