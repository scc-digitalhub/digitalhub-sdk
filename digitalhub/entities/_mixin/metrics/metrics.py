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
    """
    if isinstance(value, list):
        return handle_metric_list(metrics, key, value, overwrite)
    elif single_value:
        return handle_metric_single(metrics, key, value, overwrite)
    return handle_metric_list_append(metrics, key, value, overwrite)


def handle_metric_single(
    metrics: dict[str, MetricType],
    key: str,
    value: float,
    overwrite: bool,
) -> dict:
    """
    Handle setting a single metric value.
    """
    if key not in metrics or overwrite:
        metrics[key] = value
    return metrics


def handle_metric_list_append(
    metrics: dict[str, MetricType],
    key: str,
    value: float,
    overwrite: bool,
) -> dict:
    """
    Handle appending a single value to a metric list.
    """
    if key not in metrics or overwrite:
        metrics[key] = [value]
        return metrics
    current = metrics[key]
    if isinstance(current, list):
        current.append(value)
    else:
        metrics[key] = [current, value]
    return metrics


def handle_metric_list(
    metrics: dict[str, MetricType],
    key: str,
    value: list[int | float],
    overwrite: bool,
) -> dict:
    """
    Handle setting or extending a metric with a list of values.
    """
    if key not in metrics or overwrite:
        metrics[key] = value
        return metrics
    current = metrics[key]
    if isinstance(current, list):
        current.extend(value)
    else:
        metrics[key] = [current, *value]
    return metrics
