# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import replace

from digitalhub.stores.client.http.request import BackendReq
from digitalhub.utils.exceptions import ClientError
from digitalhub.utils.uri_utils import has_remote_scheme

# Seconds a request waits for an answer, unless it sets its own timeout.
REQUEST_TIMEOUT = 60

# Pagination of searches. A list sends only the page, and Core chooses size and sort.
PAGE_START = 0
PAGE_SIZE = 25
PAGE_SORT = "created,DESC"


def with_headers(request: BackendReq, **headers: str) -> BackendReq:
    """Return a request with the supplied headers merged into its headers."""
    return replace(request, headers={**request.headers, **headers})


def with_bearer_token(request: BackendReq, token: str) -> BackendReq:
    """Return a request with a bearer token header added."""
    return with_headers(request, Authorization=f"Bearer {token}")


def with_basic_auth(request: BackendReq, user: str, password: str) -> BackendReq:
    """Return a request with basic authentication options added."""
    return replace(request, options={**request.options, "auth": (user, password)})


def with_json_content_type(request: BackendReq) -> BackendReq:
    """Return a request with an application/json content type."""
    return with_headers(request, **{"Content-Type": "application/json"})


def with_default_timeout(request: BackendReq) -> BackendReq:
    """Return a request with ``REQUEST_TIMEOUT`` applied when it does not set its own."""
    if request.timeout is not None:
        return request
    return replace(request, timeout=REQUEST_TIMEOUT)


def with_pagination(request: BackendReq, partial: bool = False) -> BackendReq:
    """Return a request with the pagination parameters filled in; ``partial`` sets only the page."""
    params = dict(request.params)
    params.setdefault("page", PAGE_START)
    if not partial:
        params.setdefault("size", PAGE_SIZE)
        params.setdefault("sort", PAGE_SORT)
    return replace(request, params=params)


def next_page(request: BackendReq) -> BackendReq:
    """Return a request targeting the next page."""
    return replace(request, params={**request.params, "page": request.params["page"] + 1})


def sanitize_endpoint(endpoint: str) -> str:
    """
    Validate and normalize endpoint URL.
    """
    endpoint = endpoint.strip()
    if not has_remote_scheme(endpoint):
        raise ClientError("Invalid endpoint scheme. Must start with http:// or https://.")

    return endpoint.removesuffix("/")
