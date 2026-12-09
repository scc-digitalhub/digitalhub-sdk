# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.api import get_context
from digitalhub.entities._mixin.metrics.metrics import MetricType, update_metrics, validate_metric_value
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.stores.client.paths import context_path

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.metrics.protocol import MetricsEntityProtocol


class ContextEntityMetricsProcessor:
    def __init__(self, crud_processor: ContextEntityCRUDProcessor | None = None) -> None:
        self.crud_processor = ContextEntityCRUDProcessor() if crud_processor is None else crud_processor

    def get_metrics(self, obj: MetricsEntityProtocol) -> dict[str, MetricType]:
        """Return backend metrics when available, otherwise status metrics."""
        if obj._entity_has_metrics is True and obj.status.metrics:
            return obj.status.metrics
        backend_metrics = self._read_metrics(obj)
        obj._entity_has_metrics = bool(backend_metrics) or bool(obj.status.metrics)
        return obj.status.metrics or backend_metrics or {}

    def log_metric(
        self,
        obj: MetricsEntityProtocol,
        key: str,
        value: MetricType,
        overwrite: bool = False,
        single_value: bool = False,
    ) -> None:
        """Validate, aggregate, and persist one metric for an entity."""
        self._log_metric(obj, self._read_metrics(obj), key, value, overwrite, single_value)

    def log_metrics(
        self,
        obj: MetricsEntityProtocol,
        metrics: dict[str, MetricType],
        overwrite: bool = False,
    ) -> None:
        """Persist multiple metrics while preserving append and overwrite semantics."""
        # Read once: each key is aggregated with its own stored value only.
        stored_metrics = self._read_metrics(obj)
        has_metrics = bool(stored_metrics) or bool(obj.status.metrics)
        obj._entity_has_metrics = obj._entity_has_metrics or has_metrics
        for key, value in metrics.items():
            single_value = not isinstance(value, list) and (overwrite or not has_metrics or key not in stored_metrics)
            self._log_metric(obj, stored_metrics, key, value, overwrite, single_value)

    def _log_metric(
        self,
        obj: MetricsEntityProtocol,
        metrics: dict[str, MetricType],
        key: str,
        value: MetricType,
        overwrite: bool,
        single_value: bool,
    ) -> None:
        """Aggregate one metric with the stored ones and persist it."""
        validate_metric_value(value)
        if not metrics and not obj.status.metrics and not obj._entity_has_metrics:
            obj.status.metrics = {}
            self.crud_processor.update_context_entity(obj)
        metrics = update_metrics(metrics, key, value, overwrite, single_value)
        get_context(obj.project).client.put(
            f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/metrics/{key}", payload=metrics[key]
        )
        obj._entity_has_metrics = True

    def _read_metrics(self, obj: MetricsEntityProtocol) -> dict[str, MetricType]:
        """Metrics stored in the backend for ``obj``."""
        return get_context(obj.project).client.get(f"{context_path(obj.project, obj.ENTITY_TYPE, obj.id)}/metrics")
