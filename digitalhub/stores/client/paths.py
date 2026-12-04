# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any

from digitalhub.stores.client.common.constants import API_BASE, API_CONTEXT

# Pagination of searches. A list sends only the page, and Core chooses size and sort.
PAGE_START = 0
PAGE_SIZE = 25
PAGE_SORT = "created,DESC"


def base_path(entity_type: str, name: str | None = None) -> str:
    """Path of the entities outside projects, or of one of them."""
    path = f"{API_BASE}/{entity_type}s"
    return path if name is None else f"{path}/{name}"


def context_path(project: str, entity_type: str, entity_id: str | None = None) -> str:
    """Path of the entities of a type in a project, or of one of them."""
    path = f"{API_CONTEXT}/{project}/{entity_type}s"
    return path if entity_id is None else f"{path}/{entity_id}"


def search_path(project: str) -> str:
    """Path of the search in a project."""
    return f"{API_CONTEXT}/{project}/solr/search/item"


def list_params(
    q: str | None = None,
    name: str | None = None,
    kind: str | None = None,
    labels: list[str] | None = None,
    user: str | None = None,
    state: str | None = None,
    created: str | None = None,
    updated: str | None = None,
    versions: str | None = None,
    function: str | None = None,
    workflow: str | None = None,
    action: str | None = None,
    task: str | None = None,
) -> dict[str, Any]:
    """Filters of a list, without the unset ones; an unknown filter raises TypeError."""
    filters = {
        "q": q,
        "name": name,
        "kind": kind,
        "labels": labels,
        "user": user,
        "state": state,
        "created": created,
        "updated": updated,
        "versions": versions,
        "function": function,
        "workflow": workflow,
        "action": action,
        "task": task,
    }
    return {key: value for key, value in filters.items() if value is not None}


def search_params(
    query: str | None = None,
    entity_types: list[str] | None = None,
    name: str | None = None,
    kind: str | None = None,
    state: str | None = None,
    created: str | None = None,
    updated: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
) -> dict[str, Any]:
    """Solr query of a search, with the filters in ``fq``, and its first page; an unknown filter raises TypeError."""
    params: dict[str, Any] = {}
    if state is not None:
        params["state"] = state
    if query is not None:
        params["q"] = query
    fq = []
    if entity_types is not None:
        types = " OR ".join(entity_types) if isinstance(entity_types, list) else entity_types
        fq.append(f"type:({types})")
    if name is not None:
        fq.append(f'metadata.name:"{name}"')
    if kind is not None:
        fq.append(f'kind:"{kind}"')
    created = created if created is not None else "*"
    updated = updated if updated is not None else "*"
    fq.append(f"metadata.updated:[{created} TO {updated}]")
    if description is not None:
        fq.append(f'metadata.description:"{description}"')
    if labels is not None:
        fq.append(f"metadata.labels:({' AND '.join(labels)})")
    params["fq"] = fq
    return {**params, "page": PAGE_START, "size": PAGE_SIZE, "sort": PAGE_SORT}
