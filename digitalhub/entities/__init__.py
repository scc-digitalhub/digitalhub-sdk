# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from types import FunctionType

from digitalhub.entities.artifact._base.crud import new_artifact
from digitalhub.entities.artifact.artifact.crud import log_artifact, register_artifact
from digitalhub.entities.artifact.crud import (
    delete_artifact,
    get_artifact,
    get_artifact_versions,
    import_artifact,
    list_artifacts,
    load_artifact,
    update_artifact,
)
from digitalhub.entities.containerimage.crud import (
    delete_containerimage,
    get_containerimage,
    get_containerimage_versions,
    import_containerimage,
    list_containerimages,
    load_containerimage,
    new_containerimage,
    update_containerimage,
)
from digitalhub.entities.dataitem._base.crud import new_dataitem
from digitalhub.entities.dataitem.croissant.crud import log_croissant, register_croissant
from digitalhub.entities.dataitem.crud import (
    delete_dataitem,
    get_dataitem,
    get_dataitem_versions,
    import_dataitem,
    list_dataitems,
    load_dataitem,
    update_dataitem,
)
from digitalhub.entities.dataitem.dataitem.crud import log_dataitem, register_dataitem
from digitalhub.entities.dataitem.table.crud import log_table, register_table
from digitalhub.entities.function.crud import (
    delete_function,
    get_function,
    get_function_versions,
    import_function,
    list_functions,
    load_function,
    new_function,
    update_function,
)
from digitalhub.entities.model._base.crud import new_model
from digitalhub.entities.model.crud import (
    delete_model,
    get_model,
    get_model_versions,
    import_model,
    list_models,
    load_model,
    update_model,
)
from digitalhub.entities.model.model.crud import log_model, register_model
from digitalhub.entities.project.crud import (
    delete_project,
    get_or_create_project,
    get_project,
    import_project,
    list_projects,
    load_project,
    new_project,
    search_entity,
    update_project,
)
from digitalhub.entities.run.crud import delete_run, get_run, import_run, list_runs, load_run, new_run, update_run
from digitalhub.entities.secret.crud import (
    delete_secret,
    get_secret,
    import_secret,
    list_secrets,
    load_secret,
    new_secret,
    update_secret,
)
from digitalhub.entities.task.crud import (
    delete_task,
    get_task,
    import_task,
    list_tasks,
    load_task,
    new_task,
    update_task,
)
from digitalhub.entities.trigger.crud import (
    delete_trigger,
    get_trigger,
    import_trigger,
    list_triggers,
    load_trigger,
    new_trigger,
    update_trigger,
)
from digitalhub.entities.workflow.crud import (
    delete_workflow,
    get_workflow,
    get_workflow_versions,
    import_workflow,
    list_workflows,
    load_workflow,
    new_workflow,
    update_workflow,
)
from digitalhub.factory.plugins import CrudPlugin

# Each shortcut declares its project behaviour explicitly, so renaming a
# function never changes it. ``CrudPlugin(f)`` is bound to the project.


def _update(function: FunctionType) -> CrudPlugin:
    """Bound to the project; the entity must belong to it."""
    return CrudPlugin(function, validate_entity_project=True)


def _with_context(function: FunctionType) -> CrudPlugin:
    """Bound to the project as context: the entity goes into the project."""
    return CrudPlugin(function, inject_context=True)


crud_plugins: tuple[CrudPlugin, ...] = (
    # Artifact
    CrudPlugin(new_artifact),
    CrudPlugin(log_artifact),
    CrudPlugin(register_artifact),
    CrudPlugin(get_artifact),
    CrudPlugin(get_artifact_versions),
    CrudPlugin(list_artifacts),
    _with_context(import_artifact),
    _with_context(load_artifact),
    _update(update_artifact),
    CrudPlugin(delete_artifact),
    # Container image
    CrudPlugin(new_containerimage),
    CrudPlugin(get_containerimage),
    CrudPlugin(get_containerimage_versions),
    CrudPlugin(list_containerimages),
    _with_context(import_containerimage),
    _with_context(load_containerimage),
    _update(update_containerimage),
    CrudPlugin(delete_containerimage),
    # Dataitem
    CrudPlugin(new_dataitem),
    CrudPlugin(log_dataitem),
    CrudPlugin(log_table),
    CrudPlugin(log_croissant),
    CrudPlugin(register_dataitem),
    CrudPlugin(register_table),
    CrudPlugin(register_croissant),
    CrudPlugin(get_dataitem),
    CrudPlugin(get_dataitem_versions),
    CrudPlugin(list_dataitems),
    _with_context(import_dataitem),
    _with_context(load_dataitem),
    _update(update_dataitem),
    CrudPlugin(delete_dataitem),
    # Function
    CrudPlugin(new_function),
    CrudPlugin(get_function),
    CrudPlugin(get_function_versions),
    CrudPlugin(list_functions),
    _with_context(import_function),
    _with_context(load_function),
    _update(update_function),
    CrudPlugin(delete_function),
    # Model
    CrudPlugin(new_model),
    CrudPlugin(log_model),
    CrudPlugin(register_model),
    CrudPlugin(get_model),
    CrudPlugin(get_model_versions),
    CrudPlugin(list_models),
    _with_context(import_model),
    _with_context(load_model),
    _update(update_model),
    CrudPlugin(delete_model),
    # Run
    CrudPlugin(new_run),
    CrudPlugin(get_run),
    CrudPlugin(list_runs),
    _with_context(import_run),
    _with_context(load_run),
    _update(update_run),
    CrudPlugin(delete_run),
    # Secret
    CrudPlugin(new_secret),
    CrudPlugin(get_secret),
    CrudPlugin(list_secrets),
    _with_context(import_secret),
    _with_context(load_secret),
    _update(update_secret),
    CrudPlugin(delete_secret),
    # Task
    CrudPlugin(new_task),
    CrudPlugin(get_task),
    CrudPlugin(list_tasks),
    _with_context(import_task),
    _with_context(load_task),
    _update(update_task),
    CrudPlugin(delete_task),
    # Trigger
    CrudPlugin(new_trigger),
    CrudPlugin(get_trigger),
    CrudPlugin(list_triggers),
    _with_context(import_trigger),
    _with_context(load_trigger),
    _update(update_trigger),
    CrudPlugin(delete_trigger),
    # Workflow
    CrudPlugin(new_workflow),
    CrudPlugin(get_workflow),
    CrudPlugin(get_workflow_versions),
    CrudPlugin(list_workflows),
    _with_context(import_workflow),
    _with_context(load_workflow),
    _update(update_workflow),
    CrudPlugin(delete_workflow),
)
