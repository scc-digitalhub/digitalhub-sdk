# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeVar

from digitalhub.context.api import get_context
from digitalhub.entities._commons.enums import State
from digitalhub.entities._commons.utils import ensure_instance
from digitalhub.entities._mixin.material.files import MaterialFile
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.utils import check_kind_type
from digitalhub.factory.entity import entity_factory
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import context_path
from digitalhub.stores.data.api import get_store
from digitalhub.utils.exceptions import BackendError, EntityError, EntityErrorFileNotFound
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.protocol import ContextEntityProtocol
    from digitalhub.entities._mixin.material.protocol import MaterialProtocol
    from digitalhub.utils.types import SourcesOrListOfSources

logger = get_logger(__name__)
MAX_FILES_IN_STATUS = 100

EntityT = TypeVar("EntityT", bound="ContextEntityProtocol")
T = TypeVar("T")


class ContextEntityMaterialProcessor:
    def __init__(self, crud_processor: ContextEntityCRUDProcessor | None = None) -> None:
        self.crud_processor = ContextEntityCRUDProcessor() if crud_processor is None else crud_processor

    def create_material_entity(self, entity_class: type[EntityT], drop_existing: bool = False, **kwargs) -> EntityT:
        """Create a material entity of ``entity_class`` in the backend, without uploading anything."""
        return self.create_built_entity(self.build_material_entity(entity_class, **kwargs), drop_existing)

    def build_material_entity(self, entity_class: type[EntityT], **kwargs) -> EntityT:
        """Build a material entity of ``entity_class`` from parameters, related to the active run if any."""
        check_kind_type(kwargs["kind"], entity_class.ENTITY_TYPE)
        obj = ensure_instance(entity_factory.build_entity_from_params(**kwargs), entity_class)
        get_context(obj.project).register_entity(obj)
        return obj

    def create_built_entity(self, obj: EntityT, drop_existing: bool = False) -> EntityT:
        """Create ``obj`` in the backend; with ``drop_existing``, all the versions of its name are deleted first."""
        if drop_existing:
            self.crud_processor.delete_context_entity(
                obj.name,
                project=obj.project,
                entity_type=obj.ENTITY_TYPE,
                delete_all_versions=True,
            )
        self.crud_processor.create_context_entity(obj)
        return obj

    def upload_material(
        self,
        obj: MaterialProtocol,
        source: SourcesOrListOfSources,
        keep_dir_structure: bool = False,
    ) -> None:
        """Upload ``source`` to the entity path and record its files, tracking the upload state."""
        self.track_upload(obj, lambda: self._upload_files(obj, source, keep_dir_structure))

    def track_upload(self, obj: MaterialProtocol, upload: Callable[[], T]) -> T:
        """Run ``upload`` with the entity UPLOADING, then READY, or ERROR if it fails; return what ``upload`` returns."""
        try:
            self.crud_processor.patch_context_entity(obj, {"status": {"state": State.UPLOADING.value}})
            result = upload()
            status = {"state": State.READY.value, "message": None, "files": obj.status.files}
            self.crud_processor.patch_context_entity(obj, {"status": status})
            return result
        except Exception as error:
            if isinstance(error, (FileNotFoundError, EntityErrorFileNotFound)):
                msg = f"Upload failed: {error}. Please verify that the specified source files are correct and exist."
                error_type = EntityErrorFileNotFound
            else:
                msg = f"Upload failed: {error}"
                error_type = EntityError

            obj.status.message = msg
            obj.status.state = State.ERROR.value
            try:
                self.crud_processor.patch_context_entity(obj, {"status": {"state": State.ERROR.value, "message": msg}})
            except Exception as status_error:
                msg = f"{msg}; failed to persist ERROR status: {status_error}"
                obj.status.message = msg
                raise error_type(msg) from status_error

            raise error_type(msg) from error

    @contextmanager
    def as_file(self, obj: MaterialProtocol) -> Generator[str, None, None]:
        """Temporarily download an entity's material into a local directory."""
        store = get_store(obj.spec.path, obj.project)
        with TemporaryDirectory() as temp_dir:
            yield store.download(obj.spec.path, dst=Path(temp_dir))

    def download_material(
        self,
        obj: MaterialProtocol,
        destination: str | None = None,
        overwrite: bool = False,
    ) -> str:
        """Download an entity's material to an explicit or project-local path."""
        if destination is None:
            destination_path = get_context(obj.project).root / obj.ENTITY_TYPE
        else:
            destination_path = Path(destination)
        return get_store(obj.spec.path, obj.project).download(obj.spec.path, destination_path, overwrite=overwrite)

    def get_material_files(self, obj: MaterialProtocol) -> list[MaterialFile]:
        """Build file objects from backend metadata, falling back to entity status."""
        if obj.status.files is None:
            return []

        try:
            files_info = resolve_client(obj.project).list(
                f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/files/info"
            )
        except BackendError:
            logger.debug(
                f"Could not retrieve files info for entity '{obj.id}' from backend.",
                exc_info=True,
            )
            files_info = []

        if not files_info:
            files_info = obj.status.files or []
        if not files_info:
            return []

        context_root = get_context(obj.project).root / obj.ENTITY_TYPE
        return [
            MaterialFile(
                path=file_info.get("path"),
                name=file_info.get("name"),
                content_type=file_info.get("content_type"),
                size=file_info.get("size"),
                hash=file_info.get("hash"),
                last_modified=file_info.get("last_modified"),
                material_path=obj.spec.path,
                context_root=context_root,
                project=obj.project,
            )
            for file_info in (info or {} for info in files_info)
        ]

    def update_material_files(
        self,
        obj: MaterialProtocol,
        files_info: list[dict] | None = None,
    ) -> None:
        """Store small file lists on the entity and large lists through the files API."""
        if files_info is None:
            return
        if len(files_info) <= MAX_FILES_IN_STATUS:
            obj.status.files = files_info
            return

        self.crud_processor.patch_context_entity(obj, {"status": {"files": []}})
        resolve_client(obj.project).put(
            f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/files/info", payload=files_info
        )

    def _upload_files(
        self,
        obj: MaterialProtocol,
        source: SourcesOrListOfSources,
        keep_dir_structure: bool,
    ) -> None:
        store = get_store(obj.spec.path, obj.project)
        paths = store.upload(
            source,
            obj.spec.path,
            keep_dir_structure=keep_dir_structure,
        )
        files_info = store.get_file_info(obj.spec.path, paths)
        self.update_material_files(obj, files_info)
