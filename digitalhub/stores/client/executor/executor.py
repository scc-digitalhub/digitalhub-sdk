# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from digitalhub.stores.client.common.config import ClientConfig
from digitalhub.stores.client.common.enums import BackendOp
from digitalhub.stores.client.common.utils import next_page, with_pagination
from digitalhub.stores.client.compiler.compiler import BackendOperationCompiler
from digitalhub.stores.client.compiler.operation import ClientOp
from digitalhub.stores.client.http.handler import HttpRequestHandler
from digitalhub.utils.exceptions import BackendError


class ClientOpExecutor:
    """Compile and execute semantic client operations."""

    def __init__(self, http_handler: HttpRequestHandler, config: ClientConfig | None = None) -> None:
        self._compiler = BackendOperationCompiler()
        self._http_handler = http_handler
        self._config = config if config is not None else ClientConfig()

    def execute(self, operation: ClientOp) -> Any:
        """Compile and execute one semantic operation."""
        return self._http_handler.execute_request(self._compiler.compile(operation))

    def execute_list(self, operation: ClientOp) -> list[dict[str, Any]]:
        """Compile and execute a paginated semantic list operation."""
        return list(self.iter_list(operation))

    def iter_list(self, operation: ClientOp) -> Iterator[dict[str, Any]]:
        """Yield objects from a paginated list operation without buffering all pages."""
        # A search pages with the configured size and sort, a list with the backend's.
        partial = operation.operation is not BackendOp.SEARCH
        request = with_pagination(self._compiler.compile(operation), self._config, partial=partial)
        while True:
            response = self._http_handler.execute_request(request)
            yield from response["content"]
            if not response["content"] or request.params["page"] >= (response["totalPages"] - 1):
                return
            request = next_page(request)

    def execute_first(self, operation: ClientOp) -> dict[str, Any]:
        """Return the first result without loading subsequent results."""
        for obj in self.iter_list(operation):
            return obj
        raise BackendError("No object found.")
