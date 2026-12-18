# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import time
import typing
from collections.abc import Callable

from digitalhub.entities._commons.enums import State
from digitalhub.entities._commons.keys import EntityRef
from digitalhub.entities._mixin.execution.spec import FunctionSpecMixin, WorkflowSpecMixin
from digitalhub.entities.run._base.status import RunStatusWorkflow, WorkflowStep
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


def _executable_name(run: Run) -> str | None:
    """Name of the function or workflow the run executes."""
    if isinstance(run.spec, FunctionSpecMixin):
        return EntityRef.parse(run.spec.function).name
    if isinstance(run.spec, WorkflowSpecMixin):
        return EntityRef.parse(run.spec.workflow).name
    return None


def _waiting_reasons(k8s: dict | None) -> str | None:
    """Why the pods that Core lists in the k8s status of a run wait: not scheduled, or containers waiting."""
    reasons = []
    for pod in (k8s or {}).get("pods", []):
        pod_status = pod.get("status", {})
        for condition in pod_status.get("conditions", []):
            if condition.get("type") == "PodScheduled" and condition.get("status") == "False":
                reasons.append(condition.get("message") or condition.get("reason"))
        for container in pod_status.get("initContainerStatuses", []) + pod_status.get("containerStatuses", []):
            waiting = container.get("state", {}).get("waiting")
            if waiting is not None:
                reasons.append(", ".join(filter(None, (waiting.get("reason"), waiting.get("message")))))
    return "; ".join(dict.fromkeys(reason.rstrip(".") for reason in reasons if reason)) or None


def _exit_code(step: WorkflowStep) -> str:
    """Exit code of a step that failed with one, for the log; empty otherwise."""
    return "" if step.exit_code in (None, "0") else f"exit code {step.exit_code}"


def _step_text(step: WorkflowStep) -> str:
    """State of a step, with its duration and failing exit code once it finished."""
    if step.seconds is None:
        return f"is {step.state}"
    text = f"{step.state} in {_duration(step.seconds)}"
    return f"{text}, {_exit_code(step)}" if _exit_code(step) else text


def _steps_summary(steps: dict[str, WorkflowStep]) -> str:
    """One aligned line per step: name, state, duration and failing exit code."""
    name_width = max(map(len, steps))
    state_width = max(len(step.state) for step in steps.values())
    lines = []
    for name, step in steps.items():
        duration = "" if step.seconds is None else _duration(step.seconds)
        lines.append(f"  {name:<{name_width}}  {step.state:<{state_width}}  {duration}  {_exit_code(step)}".rstrip())
    return "\n".join(lines)


def _outcome_text(run: Run, result: str, elapsed: float) -> str:
    """Last line of the wait: the outcome, its time and, for a failed run, the message of Core."""
    text = f"Run {run.id} {result} in {_duration(elapsed)}"
    if run.status.state == State.ERROR.value and run.status.message:
        text += f": {run.status.message.strip().rstrip(',.')}"
    return text + "."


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
    seconds. With ``log_info`` the log tells, not at every check: the function or workflow of
    the run and its state when the wait starts; each change of state, with the reasons its pods
    wait when Core lists them; each step of a workflow run that appears or changes
    (``RunStatusWorkflow.steps``); the outcome, with the message of a failed run and a summary
    of the steps.
    """
    if timeout is not None and timeout < 0:
        raise ValueError("timeout must be non-negative.")
    if poll_interval <= 0:
        raise ValueError("poll_interval must be positive.")

    start = time.monotonic()
    announced = False
    last_state = None
    last_steps: dict[str, WorkflowStep] = {}
    while True:
        crud_processor.refresh_context_entity(run)
        elapsed = time.monotonic() - start
        result = outcome(run)
        if log_info:
            if result is None:
                reasons = _waiting_reasons(run.status.k8s)
                state = run.status.state if reasons is None else f"{run.status.state}: {reasons}"
                if not announced:
                    name = _executable_name(run)
                    label = run.kind if name is None else f"{name}, {run.kind}"
                    logger.info(f"Waiting for run {run.id} ({label}) to {goal}, state {state}.")
                    announced = True
                elif state != last_state:
                    logger.info(f"Run {run.id} is {state}.")
                last_state = state
            steps = run.status.steps() if isinstance(run.status, RunStatusWorkflow) else {}
            for step_name, step in steps.items():
                if last_steps.get(step_name) != step:
                    logger.info(f"Step {step_name} {_step_text(step)}.")
            last_steps = steps
            if result is not None:
                summary = f"\n{_steps_summary(steps)}" if steps else ""
                logger.info(f"{_outcome_text(run, result, elapsed)}{summary}")
        if result is not None:
            return run
        if timeout is not None:
            remaining = timeout - elapsed
            if remaining <= 0:
                raise TimeoutError(f"Run {run.id} did not {goal} within {timeout}s")
            time.sleep(min(poll_interval, remaining))
        else:
            time.sleep(poll_interval)
