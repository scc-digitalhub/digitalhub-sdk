# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from types import MappingProxyType
from typing import Any, TypeAlias


@dataclass(frozen=True, slots=True)
class NoOptions:
    def to_values(self) -> dict[str, Any]:
        return {}


@dataclass(frozen=True, slots=True)
class ReadAllVersionsOptions:
    name: str

    def to_values(self) -> dict[str, Any]:
        return {"versions": "all", "name": self.name}


@dataclass(frozen=True, slots=True)
class ListOptions:
    q: str | None = None
    name: str | None = None
    kind: str | None = None
    labels: list[str] | None = None
    user: str | None = None
    state: str | None = None
    created: str | None = None
    updated: str | None = None
    versions: str | None = None
    function: str | None = None
    workflow: str | None = None
    action: str | None = None
    task: str | None = None

    def to_values(self) -> dict[str, Any]:
        return _dataclass_values(self)


@dataclass(frozen=True, slots=True)
class DeleteOptions:
    cascade: bool | None = None

    def to_values(self) -> dict[str, Any]:
        return {} if self.cascade is None else {"cascade": str(self.cascade).lower()}


@dataclass(frozen=True, slots=True)
class DeleteAllVersionsOptions:
    name: str
    cascade: bool | None = None

    def to_values(self) -> dict[str, Any]:
        values = {} if self.cascade is None else {"cascade": str(self.cascade).lower()}
        return {**values, "name": self.name}


@dataclass(frozen=True, slots=True)
class SearchOptions:
    query: str | None = None
    entity_types: list[str] | None = None
    name: str | None = None
    kind: str | None = None
    state: str | None = None
    created: str | None = None
    updated: str | None = None
    description: str | None = None
    labels: list[str] | None = None

    def to_values(self) -> dict[str, Any]:
        """Return the Solr query, with the filters in ``fq``."""
        values: dict[str, Any] = {}
        if self.state is not None:
            values["state"] = self.state
        if self.query is not None:
            values["q"] = self.query
        fq = []
        if self.entity_types is not None:
            entity_types = " OR ".join(self.entity_types) if isinstance(self.entity_types, list) else self.entity_types
            fq.append(f"type:({entity_types})")
        if self.name is not None:
            fq.append(f'metadata.name:"{self.name}"')
        if self.kind is not None:
            fq.append(f'kind:"{self.kind}"')
        created = self.created if self.created is not None else "*"
        updated = self.updated if self.updated is not None else "*"
        fq.append(f"metadata.updated:[{created} TO {updated}]")
        if self.description is not None:
            fq.append(f'metadata.description:"{self.description}"')
        if self.labels is not None:
            fq.append(f"metadata.labels:({' AND '.join(self.labels)})")
        values["fq"] = fq
        return values


@dataclass(frozen=True, slots=True)
class ShareOptions:
    user: str
    unshare: bool = False
    share_id: str | None = None
    role: str | None = None

    def to_values(self) -> dict[str, Any]:
        if self.unshare:
            return {"user": self.user, "id": self.share_id}
        if self.role is None:
            return {"user": self.user}
        return {"user": self.user, "role": self.role}


@dataclass(frozen=True, slots=True)
class LogsOptions:
    state: str | None = None

    def to_values(self) -> dict[str, Any]:
        return _dataclass_values(self)


@dataclass(frozen=True, slots=True)
class StopResumeOptions:
    reason: str | None = None

    def to_values(self) -> dict[str, Any]:
        return _dataclass_values(self)


@dataclass(frozen=True, slots=True)
class OpaqueOptions:
    values: Mapping[str, Any]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))

    def to_values(self) -> dict[str, Any]:
        return dict(self.values)


OperationOptions: TypeAlias = (
    NoOptions
    | ReadAllVersionsOptions
    | ListOptions
    | DeleteOptions
    | DeleteAllVersionsOptions
    | SearchOptions
    | ShareOptions
    | LogsOptions
    | StopResumeOptions
    | OpaqueOptions
)


def _dataclass_values(options: Any) -> dict[str, Any]:
    return {
        item.name: getattr(options, item.name) for item in fields(options) if getattr(options, item.name) is not None
    }
