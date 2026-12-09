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


def _run() -> SimpleNamespace:
    return SimpleNamespace(
        project="project",
        ENTITY_TYPE="run",
        id="run-id",
        status=SimpleNamespace(metrics=None),
        _entity_has_metrics=True,
    )


def test_get_metrics_reads_the_metrics_of_the_entity(monkeypatch) -> None:
    context, client, _ = _context()
    client.get.return_value = {"accuracy": 0.9}
    monkeypatch.setattr(metrics_module, "resolve_client", Mock(return_value=context.client))

    result = ContextEntityMetricsProcessor().get_metrics(_run())

    assert result == {"accuracy": 0.9}
    client.get.assert_called_once_with("/api/v1/-/project/runs/run-id/metrics")


def test_log_metric_puts_one_metric(monkeypatch) -> None:
    context, client, _ = _context()
    client.get.return_value = {"accuracy": [0.8]}
    monkeypatch.setattr(metrics_module, "resolve_client", Mock(return_value=context.client))

    result = ContextEntityMetricsProcessor(Mock()).log_metric(_run(), "accuracy", 0.9)

    assert result is None
    client.put.assert_called_once_with("/api/v1/-/project/runs/run-id/metrics/accuracy", payload=[0.8, 0.9])


def test_log_metrics_reads_the_stored_metrics_once(monkeypatch) -> None:
    context, client, _ = _context()
    client.get.return_value = {"loss": [0.5]}
    monkeypatch.setattr(metrics_module, "resolve_client", Mock(return_value=context.client))
    model = SimpleNamespace(
        project="project",
        ENTITY_TYPE="model",
        id="model-id",
        status=SimpleNamespace(metrics=None),
        _entity_has_metrics=False,
    )

    ContextEntityMetricsProcessor().log_metrics(model, {"loss": 0.4, "accuracy": 0.9})

    client.get.assert_called_once()
    assert [(c.args[0].rsplit("/", 1)[1], c.kwargs["payload"]) for c in client.put.call_args_list] == [
        ("loss", [0.5, 0.4]),
        ("accuracy", 0.9),
    ]
