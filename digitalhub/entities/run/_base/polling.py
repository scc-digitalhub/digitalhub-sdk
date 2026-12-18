# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import time
import typing
from collections.abc import Callable

from digitalhub.entities._commons.enums import State
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
    from digitalhub.entities.run._base.entity import Run

logger = get_logger(__name__)

TERMINAL_STATES = frozenset({State.STOPPED.value, State.ERROR.value, State.COMPLETED.value})


def finished(run: Run) -> str | None:
    """Outcome of a run in a terminal state, its state; None while it is not."""
    return run.status.state if run.status.state in TERMINAL_STATES else None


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
    change of state and the outcome, not every check.
    """
    if timeout is not None and timeout < 0:
        raise ValueError("timeout must be non-negative.")
    if poll_interval <= 0:
        raise ValueError("poll_interval must be positive.")

    start = time.monotonic()
    announced = False
    last_state = None
    while True:
        crud_processor.refresh_context_entity(run)
        elapsed = time.monotonic() - start
        result = outcome(run)
        if result is not None:
            if log_info:
                minutes, seconds = divmod(round(elapsed), 60)
                logger.info(f"Run {run.id} {result} in {minutes}m{seconds:02d}s.")
            return run
        state = run.status.state
        if log_info and not announced:
            logger.info(f"Waiting for run {run.id} ({run.kind}) to {goal}, state {state}.")
            announced = True
        elif log_info and state != last_state:
            logger.info(f"Run {run.id} is {state}.")
        last_state = state
        if timeout is not None:
            remaining = timeout - elapsed
            if remaining <= 0:
                raise TimeoutError(f"Run {run.id} did not {goal} within {timeout}s")
            time.sleep(min(poll_interval, remaining))
        else:
            time.sleep(poll_interval)
