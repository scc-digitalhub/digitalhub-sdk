# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import replace

from digitalhub.stores.client.common.utils import with_json_content_type
from digitalhub.stores.client.compiler.apis.api import ClientApiBuilder
from digitalhub.stores.client.compiler.operation import ClientOp
from digitalhub.stores.client.compiler.registry import OPERATION_SPECS
from digitalhub.stores.client.http.request import BackendReq
from digitalhub.utils.generic_utils import dump_json


class BackendOperationCompiler:
    """Compile semantic backend operations into immutable HTTP requests."""

    def __init__(self) -> None:
        self._api_builder = ClientApiBuilder()

    def compile(self, request: ClientOp) -> BackendReq:
        """Compile one semantic operation into an immutable backend request."""
        spec = OPERATION_SPECS[request.operation]
        backend_request = BackendReq(
            spec.method.value,
            self._api_builder.build_api(request.category, spec.route_operation, request.target),
            operation=spec.operation_type,
            params=request.options.to_values(),
        )
        if request.payload is not None:
            backend_request = with_json_content_type(replace(backend_request, data=dump_json(request.payload)))
        return backend_request
