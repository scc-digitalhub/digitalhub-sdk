# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities.extension._base.processor import ExtensionProcessor
from digitalhub.entities.extension._base.spec import ExtensionSpec
from digitalhub.entities.extension._base.status import ExtensionStatus

if typing.TYPE_CHECKING:
    from digitalhub.utils.types import SourcesOrListOfSources


class Extension:
    """
    Extension of an entity: a document of a kind that Core defines, with
    spec, status and files, attached to the entity.

    Extensions are reached from their entity: ``entity.extensions``,
    ``entity.add_extension()`` and ``entity.delete_extension()``. The kinds
    are known only to Core, so spec and status keep every field.
    """

    ENTITY_TYPE = EntityTypes.EXTENSION.value
    _obj_attr = ("id", "name", "kind", "project", "parent", "key", "user", "spec", "status")

    def __init__(
        self,
        parent_type: str,
        project: str,
        parent: str,
        uuid: str,
        kind: str,
        spec: ExtensionSpec,
        status: ExtensionStatus,
        name: str | None = None,
        key: str | None = None,
        user: str | None = None,
    ) -> None:
        self.parent_type = parent_type
        self.project = project
        self.parent = parent
        self.id = uuid
        self.kind = kind
        self.spec = spec
        self.status = status
        self.name = name
        self.key = key
        self.user = user

    @classmethod
    def build(
        cls,
        parent_type: str,
        project: str,
        parent: str,
        kind: str,
        name: str | None = None,
        spec: dict | None = None,
    ) -> Extension:
        """Build a new extension of the entity ``parent`` of ``parent_type``."""
        return cls(
            parent_type, project, parent, build_uuid(), kind, ExtensionSpec(**(spec or {})), ExtensionStatus(), name
        )

    @classmethod
    def from_dict(cls, obj: dict, parent_type: str) -> Extension:
        """Build an extension of an entity of ``parent_type`` as Core returns it."""
        return cls(
            parent_type,
            obj["project"],
            obj["parent"],
            obj["id"],
            obj["kind"],
            ExtensionSpec.from_dict(obj.get("spec") or {}),
            ExtensionStatus.from_dict(obj.get("status") or {}),
            name=obj.get("name"),
            key=obj.get("key"),
            user=obj.get("user"),
        )

    def _update_from_dict(self, obj: dict) -> None:
        """Take the state stored in Core."""
        stored = Extension.from_dict(obj, self.parent_type)
        for name in self._obj_attr:
            setattr(self, name, getattr(stored, name))

    def to_dict(self) -> dict:
        """
        Return the extension as Core reads it, without empty fields.

        Returns
        -------
        dict
            The extension as a dictionary.
        """
        obj = {}
        for name in self._obj_attr:
            value = getattr(self, name)
            if isinstance(value, (ExtensionSpec, ExtensionStatus)):
                value = value.to_dict()
                if not value:
                    continue
            if value is not None:
                obj[name] = value
        return obj

    def upload(self, source: SourcesOrListOfSources) -> None:
        """
        Upload files to the extension and record them in its status.

        The files go to ``spec.path`` or, without it, to the folder of the
        extension in the folder of its entity, which becomes ``spec.path``.
        The extension is UPLOADING during the upload, then READY with the
        files, or ERROR if the upload fails.

        Parameters
        ----------
        source : SourcesOrListOfSources
            Local file or directory, or a list of them.

        Raises
        ------
        EntityError
            If the upload fails.
        """
        ExtensionProcessor().upload(self, source)

    def __repr__(self) -> str:
        return str(self.to_dict())
