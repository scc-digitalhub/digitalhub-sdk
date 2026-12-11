# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import context_path

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.metrics.metrics import MetricType
    from digitalhub.entities._mixin.metrics.protocol import MetricsEntityProtocol


class ContextEntityMetricsProcessor:
    def get_metrics(self, obj: MetricsEntityProtocol) -> dict[str, MetricType]:
        """Metrics of ``obj``; Core merges the stored series with ``status.metrics``."""
        return resolve_client(obj.project).get(f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/metrics")

    def log_metrics(self, obj: MetricsEntityProtocol, metrics: dict[str, MetricType], overwrite: bool = False) -> None:
        """Append ``metrics`` to their series, or replace them; the first write sets ``status.metrics`` for the console."""
        client = resolve_client(obj.project)
        path = context_path(obj.project, obj.ENTITY_TYPE, obj.id)
        if obj.status.metrics is None:
            client.patch(
                path,
                payload={
                    "kind": obj.kind,
                    "name": obj.name,
                    "project": obj.project,
                    "status": {"metrics": {}},
                    "extensions": None,
                },
            )
            obj.status.metrics = {}
        if overwrite:
            client.put(f"{path}/metrics", payload=metrics)
        else:
            client.post(f"{path}/metrics", payload=metrics)
