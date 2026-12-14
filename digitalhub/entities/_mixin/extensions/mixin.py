# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import ClassVar

from digitalhub.entities.extension._base.entity import Extension
from digitalhub.entities.extension._base.processor import ExtensionProcessor


class ExtensionsMixin:
    """Extensions of an entity: documents of kinds that Core defines, attached to the entity."""

    ENTITY_TYPE: ClassVar[str]
    _obj_attr: ClassVar[tuple[str, ...]] = ("extensions",)
    extensions: list[Extension]
    kind: str
    name: str
    id: str

    def _init_extensions(self, extensions: list[dict] | None = None) -> None:
        """Build the extensions as Core returns them."""
        self.extensions = [Extension.from_dict(extension, self.ENTITY_TYPE) for extension in extensions or []]

    def _extend_extensions(self, extensions: list[dict]) -> None:
        """Add extensions given as ``{name, kind, **spec}``, which Core creates with the entity."""
        project, parent, _ = ExtensionProcessor().locate(self)
        for extension in extensions:
            spec = {key: value for key, value in extension.items() if key not in ("kind", "name")}
            self.extensions.append(
                Extension.build(self.ENTITY_TYPE, project, parent, extension["kind"], extension.get("name"), spec)
            )

    def add_extension(self, kind: str, name: str | None = None, **spec) -> Extension:
        """
        Create an extension of the entity in Core.

        The entity must already be in Core. Core validates the spec with the
        schema of the kind and drops the fields the schema does not have.

        Parameters
        ----------
        kind : str
            Kind of the extension, as Core defines it.
        name : str, optional
            Name of the extension. Defaults to the kind.
        **spec : dict
            Spec of the extension.

        Returns
        -------
        Extension
            The extension, as Core stored it.

        Examples
        --------
        >>> extension = function.add_extension("security-report", name="bandit", analyzer="bandit")
        >>> extension.upload("report.sarif")
        """
        processor = ExtensionProcessor()
        project, parent, path = processor.locate(self)
        extension = Extension.build(self.ENTITY_TYPE, project, parent, kind, name or kind, spec)
        processor.create_extension(path, extension)
        self.extensions.append(extension)
        return extension

    def delete_extension(self, extension_id: str) -> None:
        """
        Delete an extension of the entity in Core.

        Parameters
        ----------
        extension_id : str
            Id of the extension, in ``entity.extensions`` or in the
            extension returned by ``add_extension()``.
        """
        processor = ExtensionProcessor()
        project, _, _ = processor.locate(self)
        processor.delete_extension(project, extension_id)
        self.extensions = [extension for extension in self.extensions if extension.id != extension_id]
