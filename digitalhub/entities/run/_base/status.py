# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import dataclass

from digitalhub.entities._mixin.metrics.status import MetricsStatus


class RunStatus(MetricsStatus):
    """
    Run status.
    """


@dataclass(frozen=True)
class WorkflowStep:
    """State of a step of a workflow run, with its duration in seconds and exit code once it finished."""

    state: str
    seconds: float | None = None
    exit_code: str | None = None


class RunStatusWorkflow(RunStatus):
    """Status of a run linked to a Workflow."""

    def steps(self) -> dict[str, WorkflowStep]:
        """Steps of the run by name; none by default."""
        return {}
