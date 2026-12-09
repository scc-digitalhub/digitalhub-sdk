# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._mixin.metrics.metrics as metrics_utils
import digitalhub.entities._processors.context.metrics as metrics_module
from digitalhub.entities._mixin.metrics.mixin import MetricsMixin
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.metrics import ContextEntityMetricsProcessor


def _backend(monkeypatch, metrics: dict) -> None:
    """Fake backend metrics, read and written through the client of the processor."""
    client = Mock()
    client.get.side_effect = lambda path: metrics.copy()
    client.put.side_effect = lambda path, payload: metrics.__setitem__(path.rsplit("/", 1)[1], payload)
    monkeypatch.setattr(metrics_module, "get_context", Mock(return_value=SimpleNamespace(client=client)))


def test_metrics_rechecks_backend_after_negative_lookup(monkeypatch) -> None:
    entity = MetricsMixin()
    entity.project = "project"
    entity.ENTITY_TYPE = "artifact"
    entity.id = "entity-id"
    entity.status = SimpleNamespace(metrics=None)
    entity._init_metrics_state()
    read_metrics = Mock(return_value={})
    monkeypatch.setattr(ContextEntityMetricsProcessor, "_read_metrics", read_metrics)

    assert entity.metrics == {}

    read_metrics.return_value = {"accuracy": 0.9}

    assert entity.metrics == {"accuracy": 0.9}


@pytest.mark.parametrize(
    ("value", "expected"),
    [(1, 1), (0.9, 0.9), ([1, 0.9], [1, 0.9])],
)
def test_validate_metric_value_accepts_numeric_values(value, expected) -> None:
    assert metrics_utils.validate_metric_value(value) == expected


@pytest.mark.parametrize("value", [None, "invalid", {"value": 1}, [1, "invalid"], True, False, [1, True]])
def test_validate_metric_value_rejects_non_numeric_values(value) -> None:
    with pytest.raises(ValueError, match="Invalid metric value"):
        metrics_utils.validate_metric_value(value)


@pytest.mark.parametrize(
    ("metrics", "value", "overwrite", "single_value", "expected"),
    [
        ({}, 0.9, False, True, {"accuracy": 0.9}),
        ({"accuracy": 0.8}, 0.9, False, True, {"accuracy": 0.8}),
        ({"accuracy": 0.8}, 0.9, False, False, {"accuracy": [0.8, 0.9]}),
        ({"accuracy": [0.8]}, 0.9, False, False, {"accuracy": [0.8, 0.9]}),
        ({"accuracy": [0.8]}, [0.9], False, False, {"accuracy": [0.8, 0.9]}),
        ({"accuracy": 0.8}, [0.9, 1.0], False, False, {"accuracy": [0.8, 0.9, 1.0]}),
        ({"accuracy": 0.8}, 0.9, True, True, {"accuracy": 0.9}),
    ],
)
def test_update_metrics_handles_scalar_and_list_values(
    metrics: dict,
    value,
    overwrite: bool,
    single_value: bool,
    expected: dict,
) -> None:
    assert metrics_utils.update_metrics(metrics, "accuracy", value, overwrite, single_value) == expected


def test_log_metric_initializes_status_and_updates_backend(monkeypatch) -> None:
    entity = MetricsMixin()
    entity.project = "project"
    entity.ENTITY_TYPE = "artifact"
    entity.id = "entity-id"
    entity.status = SimpleNamespace(metrics=None)
    entity.update = Mock()
    update_entity = Mock()
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)
    entity._init_metrics_state()
    _backend(monkeypatch, {})

    entity.log_metric("accuracy", 0.9)

    assert entity.status.metrics == {}
    assert entity.metrics == {"accuracy": [0.9]}
    update_entity.assert_called_once_with(entity)
    entity.update.assert_not_called()


def test_log_metric_appends_to_existing_backend_metric(monkeypatch) -> None:
    entity = MetricsMixin()
    entity.project = "project"
    entity.ENTITY_TYPE = "artifact"
    entity.id = "entity-id"
    entity.status = SimpleNamespace(metrics=None)
    entity._init_metrics_state()
    _backend(monkeypatch, {"accuracy": [0.8]})

    entity.log_metric("accuracy", 0.9)

    assert entity.metrics == {"accuracy": [0.8, 0.9]}
