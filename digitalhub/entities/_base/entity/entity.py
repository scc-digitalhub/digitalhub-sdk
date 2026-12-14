# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from abc import ABC, abstractmethod
from typing import ClassVar, Generic

from typing_extensions import TypeVar

from digitalhub.utils.generic_utils import dump_json

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.entity.spec import Spec
    from digitalhub.entities._base.entity.status import Status
    from digitalhub.entities._base.metadata.entity import Metadata

# Types of the spec and the status of an entity. A subclass whose sections are
# more precise declares them as parameters, for example
# ``Run[RunSpecPythonRunJob, RunStatusBaseRun]``; without parameters they are
# the base sections. Covariant, so that every entity is a ``BaseEntity``.
SpecT_co = TypeVar("SpecT_co", bound="Spec", default="Spec", covariant=True)
StatusT_co = TypeVar("StatusT_co", bound="Status", default="Status", covariant=True)


class BaseEntity(Generic[SpecT_co, StatusT_co]):
    """
    Base class for entity identity, metadata, spec, status, and serialization.

    An entity is a collection of metadata, specifications, and status
    representing a variety of objects handled by Digitalhub.
    """

    # Entity type
    # Need to be set in subclasses
    ENTITY_TYPE: ClassVar[str]

    # Attributes to render as dict. Need to be expanded in subclasses.
    _obj_attr: ClassVar[tuple[str, ...]] = ("kind", "metadata", "spec", "status", "user", "key")

    def __init__(
        self,
        kind: str,
        metadata: Metadata,
        spec: SpecT_co,
        status: StatusT_co,
        user: str | None = None,
    ) -> None:
        self.kind = kind
        self.metadata = metadata
        self.spec = spec
        self.status = status
        self.user = user

        # Top-level fields read from the backend that the SDK does not know.
        # They are sent back, so saving an entity read from a newer Core
        # does not drop them.
        self._extra: dict = {}

        # Need to be set in subclasses
        self.key: str

    def _update_attributes(self, obj: BaseEntity) -> None:
        """
        Take every serialized field of ``obj``, the unknown ones included.
        """
        for name in self._obj_attr:
            setattr(self, name, getattr(obj, name))
        self._extra = obj._extra

    def set_name(self, value: str) -> None:
        """
        Set the name that Core shows for the entity, in its metadata.

        The entity keeps its name, id and key: Core does not rename entities.
        Without a name in the metadata, Core shows the entity name.

        Parameters
        ----------
        value : str
            The name value.
        """
        if not isinstance(value, str):
            raise TypeError("Name must be a string.")
        self.metadata.name = value

    def set_version(self, value: str) -> None:
        """
        Set the version label that Core shows for the entity, in its metadata.

        The entity keeps its id and key. Without a label, or with the id as
        label, Core generates one when it creates the entity.

        Parameters
        ----------
        value : str
            The version value.
        """
        if not isinstance(value, str):
            raise TypeError("Version must be a string.")
        self.metadata.version = value

    def set_description(self, value: str) -> None:
        """
        Set description in entity metadata. It overwrites the existing description if already set.

        Parameters
        ----------
        value : str
            The description value.
        """
        if not isinstance(value, str):
            raise TypeError("Description must be a string.")
        self.metadata.description = value

    def add_relationship(self, relation: str, dest: str, source: str | None = None) -> None:
        """
        Add relationship to entity metadata.

        A relationship of the same type to the same target is added once,
        as Core keeps one per type and target.

        Parameters
        ----------
        relation : str
            The type of relationship.
        dest : str
            The target entity.
        source : str
            The source entity.
        """
        if self.metadata.relationships is None:
            self.metadata.relationships = []
        for existing in self.metadata.relationships:
            if existing.get("type") == relation and existing.get("dest") == dest:
                return
        obj = {"type": relation, "dest": dest}
        if source is not None:
            obj["source"] = source
        self.metadata.relationships.append(obj)

    def add_labels(self, values: list[str]) -> None:
        """
        Add multiple labels to entity metadata. If a label already exists, it is not added again.

        Parameters
        ----------
        values : list[str]
            The list of label values.
        """
        for value in values:
            self.add_label(value)

    def add_label(self, value: str) -> None:
        """
        Add a label to entity metadata. If the label already exists, it is not added again.

        Parameters
        ----------
        value : str
            The label value.
        """
        if not isinstance(value, str):
            raise TypeError(f"Label must be a string. Got {type(value)} instead.")
        if self.metadata.labels is None:
            self.metadata.labels = []
        if value not in self.metadata.labels:
            self.metadata.labels.append(value)

    def to_dict(self) -> dict:
        """
        Return the attributes listed in ``_obj_attr``, then the unknown
        top-level fields read from the backend.

        Returns
        -------
        dict
            A dictionary containing the attributes of the entity instance.
        """
        obj = {}
        for name, value in self.__dict__.items():
            if name not in self._obj_attr or value is None:
                continue
            if hasattr(value, "to_dict"):
                value = value.to_dict()
                if not value:
                    continue
            elif isinstance(value, list):
                value = [item.to_dict() if hasattr(item, "to_dict") else item for item in value]
            obj[name] = value
        return {**obj, **self._extra}

    def to_json(self) -> str:
        """
        Return the entity as JSON, as ``to_dict()`` builds it.

        Returns
        -------
        str
            A JSON string containing the attributes of the entity instance.
        """
        return dump_json(self.to_dict())

    def _post_create_hook_before_save(self) -> None:
        """
        Hook method called after the creation of the entity but before saving
        in Core.
        Can be overridden in subclasses to implement custom behavior.
        """

    def __repr__(self) -> str:
        """
        Return string representation of the entity object.
        """
        return str(self.to_dict())


class PersistedEntity(BaseEntity[SpecT_co, StatusT_co], ABC):
    """Abstract base for entities that support backend persistence."""

    @abstractmethod
    def save(self, update: bool = False) -> PersistedEntity:
        """Save the entity."""

    @abstractmethod
    def update(self) -> PersistedEntity:
        """Update the entity."""

    @abstractmethod
    def refresh(self) -> PersistedEntity:
        """Refresh the entity."""

    @abstractmethod
    def export(self) -> str:
        """Export the entity."""
