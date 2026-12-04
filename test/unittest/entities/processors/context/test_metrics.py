# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import digitalhub.entities._processors.context.metrics as metrics_module
from digitalhub.entities._processors.context.metrics import ContextEntityMetricsProcessor


def _context() -> tuple[SimpleNamespace, Mock, object]:
    client = Mock()
    context = SimpleNamespace(name="context-project", client=client)
    return context, client, object()


def test_read_metrics_gets_the_metrics_of_the_entity(monkeypatch) -> None:
    context, client, _ = _context()
    client.get.return_value = {"accuracy": 0.9}
    monkeypatch.setattr(metrics_module, "get_context", Mock(return_value=context))

    result = ContextEntityMetricsProcessor().read_metrics(
        "project",
        "run",
        "run-id",
    )

    assert result == {"accuracy": 0.9}
    client.get.assert_called_once_with("/api/v1/-/project/runs/run-id/metrics")


def test_update_metric_puts_one_metric(monkeypatch) -> None:
    context, client, _ = _context()
    monkeypatch.setattr(metrics_module, "get_context", Mock(return_value=context))

    result = ContextEntityMetricsProcessor().update_metric(
        "project",
        "run",
        "run-id",
        "accuracy",
        [0.8, 0.9],
    )

    assert result is None
    client.put.assert_called_once_with("/api/v1/-/project/runs/run-id/metrics/accuracy", payload=[0.8, 0.9])


def test_log_metrics_reads_the_stored_metrics_once(monkeypatch) -> None:
    read_metrics = Mock(return_value={"loss": [0.5]})
    update_metric = Mock()
    monkeypatch.setattr(ContextEntityMetricsProcessor, "read_metrics", read_metrics)
    monkeypatch.setattr(ContextEntityMetricsProcessor, "update_metric", update_metric)
    model = SimpleNamespace(
        project="project",
        ENTITY_TYPE="model",
        id="model-id",
        status=SimpleNamespace(metrics=None),
        _entity_has_metrics=False,
    )

    ContextEntityMetricsProcessor().log_metrics(model, {"loss": 0.4, "accuracy": 0.9})

    read_metrics.assert_called_once()
    assert [c.args[3:] for c in update_metric.call_args_list] == [("loss", [0.5, 0.4]), ("accuracy", 0.9)]
