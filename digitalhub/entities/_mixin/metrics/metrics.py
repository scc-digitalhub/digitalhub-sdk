# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

MetricType = float | int | list[float | int]


class Metric(BaseModel):
    """
    Pydantic model for validating metric values.
    """

    value: MetricType


def validate_metric_value(value: Any) -> MetricType:
    """
    Validate and convert a value to a proper metric type.
    """
    if isinstance(value, bool) or isinstance(value, list) and any(isinstance(item, bool) for item in value):
        raise ValueError("Invalid metric value. Must be a list of floats or ints or a float or an int.")

    try:
        return Metric(value=value).value
    except ValidationError as e:
        raise ValueError("Invalid metric value. Must be a list of floats or ints or a float or an int.") from e


def update_metrics(
    metrics: dict[str, MetricType],
    key: str,
    value: Any,
    overwrite: bool,
    single_value: bool,
) -> dict[str, MetricType]:
    """
    Set or update a metric value in the metrics dictionary.

    A new or overwritten metric takes the value, wrapped in a list unless it is a list or
    ``single_value``. Otherwise a list extends the stored one, a number is appended to it,
    and a ``single_value`` number leaves it as it is.
    """
    if key not in metrics or overwrite:
        metrics[key] = value if isinstance(value, list) or single_value else [value]
        return metrics
    if single_value and not isinstance(value, list):
        return metrics
    values = value if isinstance(value, list) else [value]
    current = metrics[key]
    if isinstance(current, list):
        current.extend(values)
    else:
        metrics[key] = [current, *values]
    return metrics
