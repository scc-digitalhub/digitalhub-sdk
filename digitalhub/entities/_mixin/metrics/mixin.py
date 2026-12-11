# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import ClassVar

from digitalhub.entities._mixin.metrics.metrics import MetricType
from digitalhub.entities._processors.context.metrics import ContextEntityMetricsProcessor

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.metrics.protocol import MetricsEntityProtocol


class MetricsMixin:
    """Mixin for entities that expose metric logging and retrieval; its methods require a ``MetricsEntityProtocol``."""

    ENTITY_TYPE: ClassVar[str]
    project: str
    kind: str
    name: str
    id: str
    key: str

    @property
    def metrics(self: MetricsEntityProtocol) -> dict[str, MetricType]:
        """
        Get the metrics of the entity.

        A series whose points were written together, with steps 0..n-1, is returned
        as a number or a list of numbers; any other series as a point or a list of
        points (``{"_time": ..., "step": ..., "value": ...}``).

        Returns
        -------
        dict[str, MetricType]
            Metrics by name.
        """
        return ContextEntityMetricsProcessor().get_metrics(self)

    def log_metric(
        self: MetricsEntityProtocol,
        key: str,
        value: MetricType,
        overwrite: bool = False,
        single_value: bool = False,
    ) -> None:
        """
        Log a metric of the entity.

        A metric is a series of points named by ``key``. The value is a number, a list
        of numbers, a point or a list of points. A point is a dict with ``value`` and
        optionally ``step`` and ``_time`` (epoch milliseconds, the write time when
        missing). Numbers get the next steps of the series. By default the value is
        appended to the series.

        Parameters
        ----------
        key : str
            Name of the metric.
        value : MetricType
            Value of the metric.
        overwrite : bool
            If True, replace the series.
        single_value : bool
            If True, replace the series, as with ``overwrite``.

        Examples
        --------
        Append a value
        >>> entity.log_metric("loss", 0.002)

        Append a list of values
        >>> entity.log_metric(
        ...     "loss",
        ...     [
        ...         0.0018,
        ...         0.0015,
        ...     ],
        ... )

        Append a point with an explicit step
        >>> entity.log_metric(
        ...     "loss",
        ...     {"step": 100, "value": 0.0012},
        ... )

        Replace the series with a single value
        >>> entity.log_metric(
        ...     "accuracy",
        ...     0.9,
        ...     overwrite=True,
        ... )
        """
        ContextEntityMetricsProcessor().log_metrics(self, {key: value}, overwrite or single_value)

    def log_metrics(
        self: MetricsEntityProtocol,
        metrics: dict[str, MetricType],
        overwrite: bool = False,
    ) -> None:
        """
        Log many metrics of the entity in one request.

        Each value is appended to its series, as in ``log_metric``.

        Parameters
        ----------
        metrics : dict[str, MetricType]
            Metrics to log, by name.
        overwrite : bool
            If True, replace the series.

        Examples
        --------
        Append to many metrics
        >>> entity.log_metrics(
        ...     {
        ...         "loss": 0.002,
        ...         "accuracy": 0.95,
        ...     }
        ... )

        Append points
        >>> entity.log_metrics(
        ...     {
        ...         "loss": [
        ...             {"step": 1, "value": 0.1},
        ...             {"step": 2, "value": 0.05},
        ...         ],
        ...         "epoch": 10,
        ...     }
        ... )

        Replace the series
        >>> entity.log_metrics(
        ...     {
        ...         "loss": 0.0005,
        ...         "accuracy": 0.98,
        ...     },
        ...     overwrite=True,
        ... )

        See Also
        --------
        log_metric
        """
        ContextEntityMetricsProcessor().log_metrics(self, metrics, overwrite)
