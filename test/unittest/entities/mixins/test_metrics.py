# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

from digitalhub.entities._mixin.metrics.mixin import MetricsMixin
from digitalhub.entities._processors.context.metrics import ContextEntityMetricsProcessor


@pytest.mark.parametrize(
    ("overwrite", "single_value", "replace"),
    [(False, False, False), (True, False, True), (False, True, True)],
)
def test_log_metric_logs_one_metric(monkeypatch, overwrite: bool, single_value: bool, replace: bool) -> None:
    log_metrics = Mock()
    monkeypatch.setattr(ContextEntityMetricsProcessor, "log_metrics", log_metrics)
    entity = MetricsMixin()

    entity.log_metric("accuracy", 0.9, overwrite=overwrite, single_value=single_value)

    log_metrics.assert_called_once_with(entity, {"accuracy": 0.9}, replace)


def test_metrics_reads_them_from_the_backend(monkeypatch) -> None:
    monkeypatch.setattr(ContextEntityMetricsProcessor, "get_metrics", Mock(return_value={"accuracy": 0.9}))

    assert MetricsMixin().metrics == {"accuracy": 0.9}
