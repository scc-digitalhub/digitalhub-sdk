# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._mixin.metrics.status import MetricsStatus


class RunStatus(MetricsStatus):
    """
    Run status.
    """


class RunStatusWorkflow(RunStatus):
    """Status of a run linked to a Workflow."""

    def steps(self) -> dict[str, tuple[str, float | None]]:
        """Steps of the run by name, with their state and, once finished, their duration in seconds; none by default."""
        return {}
