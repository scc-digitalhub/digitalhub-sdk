# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.api import get_default_store
from digitalhub.entities._base.context.entity import ContextEntity
from digitalhub.entities._commons.enums import EntityTypes, State
from digitalhub.entities._commons.keys import EntityRef
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import base_path, context_path
from digitalhub.stores.data.api import get_store
from digitalhub.utils.exceptions import EntityError

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.extensions.mixin import ExtensionsMixin
    from digitalhub.entities.extension._base.entity import Extension
    from digitalhub.utils.types import SourcesOrListOfSources


class ExtensionProcessor:
    """Create, delete and upload the extensions of an entity."""

    def locate(self, entity: ExtensionsMixin) -> tuple[str, str, str]:
        """Return the project of ``entity``, its reference as parent and the path of its extensions in Core."""
        if isinstance(entity, ContextEntity):
            project = entity.project
            path = context_path(project, entity.ENTITY_TYPE, entity.id)
        else:
            project = entity.name
            path = base_path(EntityTypes.PROJECT.value, project)
        parent = str(EntityRef(entity.kind, project, id=entity.id, name=entity.name))
        return project, parent, f"{path}/extensions"

    def create_extension(self, path: str, extension: Extension) -> None:
        """Create ``extension`` at ``path``, the extensions of its entity, and update it with the stored state."""
        stored = resolve_client(extension.project).post(path, payload=extension.to_dict())
        extension._update_from_dict(stored)

    def delete_extension(self, project: str, extension_id: str) -> None:
        """Delete the extension ``extension_id`` of ``project`` in Core."""
        resolve_client(project).delete(context_path(project, EntityTypes.EXTENSION.value, extension_id))

    def upload(self, extension: Extension, source: SourcesOrListOfSources) -> None:
        """
        Upload ``source`` to the extension path and record its files, tracking the upload state.

        Without ``spec.path`` the path is the folder that Core gives the extension, inside the folder of its entity.
        """
        path = extension.spec.path
        if path is None:
            parent = EntityRef.parse(extension.parent)
            path = (
                f"{get_default_store(extension.project)}/{extension.project}/{extension.parent_type}"
                f"/{parent.name}/{parent.id}/extensions/{extension.name}/"
            )
            extension.spec.path = path
        extension.status.state = State.UPLOADING.value
        self._put(extension)
        try:
            store = get_store(path, extension.project)
            files = store.get_file_info(path, store.upload(source, path))
        except Exception as error:
            extension.status.state = State.ERROR.value
            extension.status.message = f"Upload failed: {error}"
            self._put(extension)
            raise EntityError(extension.status.message) from error
        extension.status.state = State.READY.value
        extension.status.files = files
        self._put(extension)

    def _put(self, extension: Extension) -> None:
        """Save ``extension`` in Core and update it with the stored state."""
        path = context_path(extension.project, EntityTypes.EXTENSION.value, extension.id)
        extension._update_from_dict(resolve_client(extension.project).put(path, payload=extension.to_dict()))
