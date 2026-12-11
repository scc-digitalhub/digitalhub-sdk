# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._processors.context.metrics as metrics_module
from digitalhub.entities._processors.context.metrics import ContextEntityMetricsProcessor

PATH = "/api/v1/-/project/runs/run-id"


def _run(metrics: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        project="project",
        ENTITY_TYPE="run",
        kind="python+job:run",
        name="run-id",
        id="run-id",
        status=SimpleNamespace(metrics=metrics),
    )


@pytest.fixture
def client(monkeypatch) -> Mock:
    client = Mock()
    monkeypatch.setattr(metrics_module, "resolve_client", Mock(return_value=client))
    return client


def test_get_metrics_reads_the_metrics_of_the_entity(client) -> None:
    client.get.return_value = {"accuracy": 0.9}

    assert ContextEntityMetricsProcessor().get_metrics(_run()) == {"accuracy": 0.9}
    client.get.assert_called_once_with(f"{PATH}/metrics")


def test_first_log_sets_status_metrics_with_a_patch(client) -> None:
    run = _run()

    ContextEntityMetricsProcessor().log_metrics(run, {"loss": 0.4})

    client.patch.assert_called_once_with(
        PATH,
        payload={
            "kind": "python+job:run",
            "name": "run-id",
            "project": "project",
            "status": {"metrics": {}},
            "extensions": None,
        },
    )
    client.post.assert_called_once_with(f"{PATH}/metrics", payload={"loss": 0.4})
    assert run.status.metrics == {}


@pytest.mark.parametrize(("overwrite", "method"), [(False, "post"), (True, "put")])
def test_log_metrics_appends_or_replaces_in_one_request(client, overwrite: bool, method: str) -> None:
    metrics = {"loss": [{"step": 1, "value": 0.4}], "accuracy": 0.9}

    ContextEntityMetricsProcessor().log_metrics(_run({}), metrics, overwrite)

    client.patch.assert_not_called()
    getattr(client, method).assert_called_once_with(f"{PATH}/metrics", payload=metrics)
