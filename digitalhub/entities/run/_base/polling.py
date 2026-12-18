# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import time
import typing
from collections.abc import Callable

from digitalhub.entities._commons.enums import State
from digitalhub.entities.run._base.status import RunStatusWorkflow
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
    from digitalhub.entities.run._base.entity import Run

logger = get_logger(__name__)

TERMINAL_STATES = frozenset({State.STOPPED.value, State.ERROR.value, State.COMPLETED.value})


def finished(run: Run) -> str | None:
    """Outcome of a run in a terminal state, its state; None while it is not."""
    return run.status.state if run.status.state in TERMINAL_STATES else None


def _duration(seconds: float) -> str:
    """Seconds as minutes and seconds, for the log."""
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes}m{seconds:02d}s"


def _log_steps(steps: dict[str, tuple[str, float | None]], last_steps: dict[str, tuple[str, float | None]]) -> None:
    """Log the steps that are not in ``last_steps`` or changed since."""
    for name, (state, seconds) in steps.items():
        if last_steps.get(name) == (state, seconds):
            continue
        if seconds is None:
            logger.info(f"Step {name} is {state}.")
        else:
            logger.info(f"Step {name} {state} in {_duration(seconds)}.")


def wait_until(
    crud_processor: ContextEntityCRUDProcessor,
    run: Run,
    outcome: Callable[[Run], str | None],
    goal: str,
    log_info: bool = True,
    timeout: float | None = None,
    poll_interval: float = 5.0,
) -> Run:
    """
    Refresh a run until ``outcome`` tells what happened to it, and return the refreshed run.

    ``outcome`` returns what happened, for the log, or None to keep waiting. ``goal`` names
    what the run is waited for, in the log and in the TimeoutError raised when ``timeout``
    expires; a ``timeout`` of None waits forever. The run is checked every ``poll_interval``
    seconds. With ``log_info`` the log tells the state of the run when the wait starts, each
    change of state, each step of a workflow run that appears or changes
    (``RunStatusWorkflow.steps``) and the outcome, not every check.
    """
    if timeout is not None and timeout < 0:
        raise ValueError("timeout must be non-negative.")
    if poll_interval <= 0:
        raise ValueError("poll_interval must be positive.")

    start = time.monotonic()
    announced = False
    last_state = None
    last_steps: dict[str, tuple[str, float | None]] = {}
    while True:
        crud_processor.refresh_context_entity(run)
        elapsed = time.monotonic() - start
        result = outcome(run)
        if log_info:
            state = run.status.state
            if result is None and not announced:
                logger.info(f"Waiting for run {run.id} ({run.kind}) to {goal}, state {state}.")
                announced = True
            elif result is None and state != last_state:
                logger.info(f"Run {run.id} is {state}.")
            last_state = state
            if isinstance(run.status, RunStatusWorkflow):
                steps = run.status.steps()
                _log_steps(steps, last_steps)
                last_steps = steps
            if result is not None:
                logger.info(f"Run {run.id} {result} in {_duration(elapsed)}.")
        if result is not None:
            return run
        if timeout is not None:
            remaining = timeout - elapsed
            if remaining <= 0:
                raise TimeoutError(f"Run {run.id} did not {goal} within {timeout}s")
            time.sleep(min(poll_interval, remaining))
        else:
            time.sleep(poll_interval)
