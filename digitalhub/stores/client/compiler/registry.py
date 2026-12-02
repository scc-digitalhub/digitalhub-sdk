# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import dataclass

from digitalhub.stores.client.common.enums import BackendOp, HttpMethod, OpsType


@dataclass(frozen=True, slots=True)
class OpsSpec:
    """Compilation rules for one semantic backend operation."""

    method: HttpMethod
    operation_type: OpsType
    route_operation: BackendOp


OPERATION_SPECS: dict[BackendOp, OpsSpec] = {
    BackendOp.CREATE: OpsSpec(HttpMethod.POST, OpsType.ENTITY_CREATE, BackendOp.CREATE),
    BackendOp.READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.READ),
    BackendOp.READ_ALL_VERSIONS: OpsSpec(HttpMethod.GET, OpsType.ENTITY_LIST, BackendOp.LIST),
    BackendOp.UPDATE: OpsSpec(HttpMethod.PUT, OpsType.ENTITY_UPDATE, BackendOp.UPDATE),
    BackendOp.DELETE: OpsSpec(HttpMethod.DELETE, OpsType.ENTITY_DELETE, BackendOp.DELETE),
    BackendOp.DELETE_ALL_VERSIONS: OpsSpec(HttpMethod.DELETE, OpsType.ENTITY_DELETE, BackendOp.DELETE_ALL_VERSIONS),
    BackendOp.LIST: OpsSpec(HttpMethod.GET, OpsType.ENTITY_LIST, BackendOp.LIST),
    BackendOp.SEARCH: OpsSpec(HttpMethod.GET, OpsType.ENTITY_SEARCH, BackendOp.SEARCH),
    BackendOp.STOP: OpsSpec(HttpMethod.POST, OpsType.ENTITY_CREATE, BackendOp.STOP),
    BackendOp.RESUME: OpsSpec(HttpMethod.POST, OpsType.ENTITY_CREATE, BackendOp.RESUME),
    BackendOp.SHARE: OpsSpec(HttpMethod.POST, OpsType.ENTITY_CREATE, BackendOp.SHARE),
    BackendOp.SHARE_READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.SHARE),
    BackendOp.UNSHARE: OpsSpec(HttpMethod.DELETE, OpsType.ENTITY_DELETE, BackendOp.SHARE),
    BackendOp.DATA_READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.DATA),
    BackendOp.DATA_UPDATE: OpsSpec(HttpMethod.PUT, OpsType.ENTITY_UPDATE, BackendOp.DATA),
    BackendOp.FILES_READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.FILES),
    BackendOp.FILES_UPDATE: OpsSpec(HttpMethod.PUT, OpsType.ENTITY_UPDATE, BackendOp.FILES),
    BackendOp.LOGS_READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.LOGS),
    BackendOp.METRICS_READ: OpsSpec(HttpMethod.GET, OpsType.ENTITY_READ, BackendOp.METRICS),
    BackendOp.METRICS_UPDATE: OpsSpec(HttpMethod.PUT, OpsType.ENTITY_UPDATE, BackendOp.METRICS),
}
