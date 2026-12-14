# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from pathlib import Path
from typing import Any
from warnings import warn

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._commons.keys import EntityKey
from digitalhub.entities._commons.utils import ensure_instance
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor, warn_discarded_extensions
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities.function._base.entity import Function
from digitalhub.entities.workflow._base.entity import Workflow
from digitalhub.factory.entity import entity_factory
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import base_path, search_params, search_path
from digitalhub.stores.session import get_session
from digitalhub.utils.exceptions import BackendError, EntityAlreadyExistsError, EntityError, EntityNotExistsError
from digitalhub.utils.io_utils import read_yaml, write_yaml
from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.uri_utils import has_local_scheme

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities._base.entity.entity import BaseEntity
    from digitalhub.entities.project._base.entity import Project

logger = get_logger(__name__)

# Sections of the project spec that list entities, and the type of each.
SECTIONS = {
    "artifacts": EntityTypes.ARTIFACT.value,
    "dataitems": EntityTypes.DATAITEM.value,
    "models": EntityTypes.MODEL.value,
    "functions": EntityTypes.FUNCTION.value,
    "workflows": EntityTypes.WORKFLOW.value,
}
# Executables are imported and loaded with their tasks.
EXECUTABLE_CLASSES = {EntityTypes.FUNCTION.value: Function, EntityTypes.WORKFLOW.value: Workflow}
# Metadata kept by the reference to an entity that is not embedded, as Core does.
BASE_METADATA = ("project", "name", "description", "created", "updated", "labels")


def _as_project(entity: BaseEntity) -> Project:
    """
    Check that an entity built from backend data or a file is a project.

    The project entity imports this processor, so the class cannot be
    imported here: the check uses the entity type.
    """
    if entity.ENTITY_TYPE != EntityTypes.PROJECT.value:
        raise EntityError(f"Expected a project, got {type(entity).__name__}.")
    return typing.cast("Project", entity)


class ProjectProcessor:
    """Backend operations of projects: CRUD, import/export, sharing and search of their entities."""

    def __init__(self, crud_processor: ContextEntityCRUDProcessor | None = None) -> None:
        self.crud_processor = ContextEntityCRUDProcessor() if crud_processor is None else crud_processor

    @staticmethod
    def _registered(obj: dict) -> Project:
        """
        Build a project from backend state and keep its data in the project session.

        Project data change only here, or when a context reads a project it
        lacks: building a project elsewhere, from a listing or a YAML file,
        leaves them alone.
        """
        project = _as_project(entity_factory.build_entity_from_dict(obj))
        get_session().project(project.name).remember(project.spec.config, project.spec.source)
        return project

    def create_project_entity(self, project: Project) -> Project:
        """Create ``project`` in the backend, register its context and update it with the stored state."""
        payload = project.to_dict()
        stored = resolve_client().post(base_path(project.ENTITY_TYPE), payload=payload)
        warn_discarded_extensions(payload, stored)
        project._update_attributes(self._registered(stored))
        return project

    def create_project_entity_from_params(self, **kwargs) -> Project:
        """Build a project from parameters, then create it."""
        return self.create_project_entity(_as_project(entity_factory.build_entity_from_params(**kwargs)))

    def read_project_entity(self, name: str) -> Project:
        """Read a project from the backend and register its context."""
        stored = resolve_client().get(base_path(EntityTypes.PROJECT.value, name))
        return self._registered(stored)

    def refresh_project_entity(self, project: Project) -> Project:
        """Update ``project`` with the backend state."""
        project._update_attributes(self.read_project_entity(project.name))
        return project

    def list_project_entities(self) -> list[Project]:
        """List the projects; listing registers no context."""
        stored = resolve_client().list(base_path(EntityTypes.PROJECT.value))
        return [_as_project(entity_factory.build_entity_from_dict(obj)) for obj in stored]

    def import_project_entity(self, file: str, reset_id: bool = False) -> Project:
        obj: dict = read_yaml(file)
        obj["status"] = {}
        ent = _as_project(entity_factory.build_entity_from_dict(obj))

        try:
            self.create_project_entity(ent)
        except EntityAlreadyExistsError:
            msg = f"Entity {ent.name} already exists."
            if not reset_id:
                raise EntityError(f"{msg} If you want to update it, use load instead.")
            ent = self.read_project_entity(ent.name)
            self._import_entities(ent.name, obj, reset_id=reset_id)
            warn(f"{msg} Other entities ids have been imported.")
            return ent

        self._import_entities(ent.name, obj, reset_id=reset_id)
        return ent

    def load_project_entity(self, file: str) -> Project:
        obj: dict = read_yaml(file)
        ent = _as_project(entity_factory.build_entity_from_dict(obj))

        try:
            self.update_project_entity(ent)
        except EntityNotExistsError:
            self.create_project_entity(ent)

        self._load_entities(obj)
        return ent

    def export_project_entity(self, project: Project) -> str:
        """
        Write the project as YAML in its source folder, with the latest version of its entities.

        Embedded entities are written whole in the project file. The others are
        exported to their own files, and the project file keeps a reference to each file.
        """
        obj = project.to_dict()
        for section, entity_type in SECTIONS.items():
            obj["spec"][section] = [
                self._export_entry(entity)
                for entity in self.crud_processor.list_context_entities(project.name, entity_type)
            ]
        root = Path(project.spec.source)
        root.mkdir(parents=True, exist_ok=True)
        pth = root / f"{project.ENTITY_TYPE}s-{project.name}.yaml"
        write_yaml(pth, obj)
        return str(pth)

    @staticmethod
    def _export_entry(entity: ContextEntity) -> dict:
        """The entity if it is embedded; otherwise a reference to the file the entity is exported to."""
        obj = entity.to_dict()
        if entity.metadata.embedded:
            return obj
        reference = {key: value for key, value in obj.items() if key not in ("spec", "status")}
        metadata = {key: value for key, value in obj["metadata"].items() if key in BASE_METADATA}
        # export() of the entity, not of the CRUD processor:
        # executables write their source file too.
        reference["metadata"] = {**metadata, "ref": entity.export()}
        return reference

    def _import_entities(self, project: str, obj: dict, reset_id: bool = False) -> None:
        """Create in ``project`` the entities listed in a project file."""
        for section, entity_type in SECTIONS.items():
            for entity in obj.get("spec", {}).get(section, []):
                ref = entity["metadata"].get("ref")
                if self._is_embedded(entity):
                    # The embedded field may be missing from the metadata.
                    if entity["metadata"].get("embedded") is None:
                        entity["metadata"]["embedded"] = True

                    if reset_id:
                        new_id = build_uuid()
                        entity["id"] = new_id
                        entity["metadata"]["version"] = new_id

                    try:
                        self.crud_processor.create_context_entity(
                            entity_factory.build_entity_from_dict(entity, entity_type=entity_type)
                        )
                    except EntityAlreadyExistsError:
                        pass
                elif ref is not None and has_local_scheme(ref):
                    try:
                        if entity_type in EXECUTABLE_CLASSES:
                            ContextEntityExecutableProcessor(self.crud_processor).import_executable_entity(
                                EXECUTABLE_CLASSES[entity_type], file=ref, reset_id=reset_id, context=project
                            )
                        else:
                            self.crud_processor.import_context_entity(file=ref, reset_id=reset_id, context=project)
                    except FileNotFoundError:
                        raise EntityError(f"File not found: {ref}.")

    def _load_entities(self, obj: dict) -> None:
        """Create or update the entities that a project file references by file."""
        for section, entity_type in SECTIONS.items():
            for entity in obj.get("spec", {}).get(section, []):
                ref = entity["metadata"].get("ref")
                if not self._is_embedded(entity) and ref is not None and has_local_scheme(ref):
                    try:
                        if entity_type in EXECUTABLE_CLASSES:
                            ContextEntityExecutableProcessor(self.crud_processor).load_executable_entity(
                                EXECUTABLE_CLASSES[entity_type], ref
                            )
                        else:
                            self.crud_processor.load_context_entity(ref)
                    except FileNotFoundError:
                        raise EntityError(f"File not found: {ref}.")

    @staticmethod
    def _is_embedded(entity: dict) -> bool:
        """Whether the project file contains the entity itself, not a reference to its file."""
        metadata_embedded = entity["metadata"].get("embedded", False)
        no_status = entity.get("status", None) is None
        no_spec = entity.get("spec", None) is None
        return metadata_embedded or not (no_status and no_spec)

    def update_project_entity(self, project: Project) -> Project:
        """Update ``project`` in the backend, leaving its stored extensions, register its context and update it."""
        payload = {**project.to_dict(), "extensions": None}
        stored = resolve_client().put(base_path(project.ENTITY_TYPE, project.name), payload=payload)
        project._update_attributes(self._registered(stored))
        return project

    def delete_project_entity(self, name: str, cascade: bool = True, clean_context: bool = True) -> dict:
        """Delete a project; its context is removed only after the backend deleted it."""
        response = resolve_client().delete(
            base_path(EntityTypes.PROJECT.value, name), params={"cascade": str(cascade).lower()}
        )
        if clean_context:
            get_session().forget_project(name)
        return response

    def get_project_workflow(self, project: str, workflow: str | None = None) -> Workflow:
        """Return the workflow of ``project`` with this name or key, ``main`` by default."""
        identifier = "main" if workflow is None else workflow
        entity = self.crud_processor.read_context_entity(
            identifier, entity_type=EntityTypes.WORKFLOW.value, project=project
        )
        return ensure_instance(entity, Workflow)

    def share_project_entity(self, name: str, user: str, unshare: bool = False, role: str | None = None) -> None:
        client = resolve_client()
        path = f"{base_path(EntityTypes.PROJECT.value, name)}/share"
        if unshare:
            for u in client.get(path):
                if u["user"] == user:
                    client.delete(path, params={"user": user, "id": u["id"]})
                    return
            raise ValueError(f"User '{user}' does not have access to project.")
        params = {"user": user} if role is None else {"user": user, "role": role}
        client.post(path, payload={}, params=params)

    def search_entity(self, project: str, **filters) -> tuple[list[ContextEntity], list[dict]]:
        """Search the entities of ``project`` with the filters of ``search_params()``; also returns the dead ones."""
        entities = resolve_client(project).list(search_path(project), params=search_params(**filters))
        living_entities = []
        dead_entities = []
        for entity in entities:
            try:
                entity_type = EntityKey.parse(entity["key"]).entity_type
                if self._has_full_entity_data(entity):
                    living_entity = entity_factory.build_entity_from_dict(entity, entity_type=entity_type)
                else:
                    living_entity = self.crud_processor.read_context_entity(
                        entity["key"],
                        entity_type=entity_type,
                    )
                living_entities.append(living_entity)
            except BackendError:
                logger.debug(
                    f"Entity '{entity.get('key', 'unknown')}' could not be read from backend",
                    exc_info=True,
                )
                dead_entities.append(entity)
        return living_entities, dead_entities

    @staticmethod
    def _has_full_entity_data(entity: dict[str, Any]) -> bool:
        """Check whether search returned enough data to build an entity without a read."""
        identity_fields = ("key", "kind", "id", "name", "project")
        return (
            all(entity.get(field) for field in identity_fields)
            and isinstance(entity.get("metadata", {}), dict)
            and isinstance(entity.get("spec"), dict)
            and isinstance(entity.get("status", {}), dict)
        )
