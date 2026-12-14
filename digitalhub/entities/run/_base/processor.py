# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.entities._commons.enums import EntityKinds, State
from digitalhub.entities._commons.utils import ensure_instance
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities.log._base.entity import Log
from digitalhub.entities.run._base.polling import finished, wait_until
from digitalhub.entities.run._base.serve_processor import RunServeProcessor
from digitalhub.factory.entity import entity_factory
from digitalhub.factory.registry import registry
from digitalhub.stores.api import resolve_client
from digitalhub.stores.client.paths import context_path
from digitalhub.utils.exceptions import EntityError
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from digitalhub.entities.run._base.entity import Run
    from digitalhub.runtimes._base import Runtime

logger = get_logger(__name__)

# States a local run goes through. Core keeps the state machine of the runs it
# executes, and takes the status of local runs as the SDK sends it: only the
# transitions the SDK makes are listed.
LOCAL_RUN_TRANSITIONS: dict[str, frozenset[str]] = {
    State.CREATED.value: frozenset({State.BUILT.value}),
    State.BUILT.value: frozenset({State.READY.value}),
    State.READY.value: frozenset({State.RUNNING.value}),
    State.RUNNING.value: frozenset({State.COMPLETED.value, State.ERROR.value}),
}


class RunProcessor:
    """Lifecycle of a run: build, execution, wait and logs."""

    def __init__(self, crud_processor: ContextEntityCRUDProcessor | None = None) -> None:
        self.crud_processor = ContextEntityCRUDProcessor() if crud_processor is None else crud_processor

    def execute(self, run: Run, wait: bool = False, log_info: bool = True) -> Run:
        """Build and execute local runs, or wait for backend execution when requested."""
        if not run.local_execution():
            return self.wait(run, log_info=log_info) if wait else run

        self.build(run)
        return self.run(run)

    def build(self, run: Run) -> None:
        """Move a run to BUILT; Core builds its spec from the executable and the task. A kind without runtime raises."""
        registry.get_runtime_builder(run.kind)
        self._transition(run, State.BUILT)

    def run(self, run: Run) -> Run:
        """Execute the run state machine and persist the resulting status; a kind without runtime raises first."""
        registry.get_runtime_builder(run.kind)
        self.crud_processor.refresh_context_entity(run)
        self.start_execution(run)
        try:
            run._setup_execution()
            status = self._build_runtime(run).run(run)
            if run.local_execution():
                self._check_transition(run, status.get("state"))
            else:
                status.pop("state", None)
            self.crud_processor.patch_context_entity(run, {"status": status})
        except BaseException as error:
            self._save_error(run, error)
            raise
        finally:
            self.end_execution(run)
        return run

    def _save_error(self, run: Run, error: BaseException) -> None:
        """Move a local run to ERROR, or save the message of a remote one; a failure here is only logged."""
        message = str(error) if isinstance(error, Exception) else type(error).__name__
        try:
            if run.local_execution():
                self._transition(run, State.ERROR, message)
            else:
                self.crud_processor.patch_context_entity(run, {"status": {"message": message}})
        except Exception:
            logger.exception(f"Unable to save the error of run {run.id}.")

    def start_execution(self, run: Run) -> None:
        """Register the run as the active one and move a local run to READY, then RUNNING."""
        if run.local_execution():
            self._check_transition(run, State.READY.value)

        context = run._context()
        context.set_run(run)
        try:
            if run.local_execution():
                self._transition(run, State.READY)
                self._transition(run, State.RUNNING)
        except BaseException:
            context.unset_run()
            raise

    def end_execution(self, run: Run) -> None:
        """Unregister the active run from its context."""
        run._context().unset_run()

    def wait(
        self,
        run: Run,
        log_info: bool = True,
        timeout: float | None = None,
        poll_interval: float = 5.0,
    ) -> Run:
        """
        Wait until a run reaches a terminal state.

        A serve run waits for its service instead (``RunServeProcessor``).
        """
        if RunServeProcessor.is_serve(run):
            return RunServeProcessor(self.crud_processor).wait(
                run,
                log_info=log_info,
                timeout=timeout,
                poll_interval=poll_interval,
            )
        return wait_until(
            self.crud_processor,
            run,
            finished,
            "finish",
            log_info=log_info,
            timeout=timeout,
            poll_interval=poll_interval,
        )

    def read_logs(
        self,
        run: Run,
        as_entity: bool = False,
        state: str | None = None,
    ) -> list[Log] | list[str | None]:
        """Read and build logs associated with a run. A log without content has ``None`` as text."""
        objects: list[dict] = resolve_client(run.project).get(
            f"{context_path(run.project, run.ENTITY_TYPE, run.id)}/logs",
            params={} if state is None else {"state": state},
        )
        logs = []
        for obj in objects:
            content = obj.pop("content", None)
            obj["kind"] = EntityKinds.LOG_LOG.value
            log = ensure_instance(entity_factory.build_entity_from_dict(obj), Log)
            log.set_content(content)
            logs.append(log)
        if as_entity:
            return logs
        return [log.text for log in logs]

    @staticmethod
    def _build_runtime(run: Run) -> Runtime:
        """
        Build the runtime of the run's kind.
        """
        return registry.get_runtime_builder(run.kind).build(project=run.project)

    def _transition(self, run: Run, state: State, message: str | None = None) -> None:
        """Move ``run`` to ``state``, with an optional message; a local run must allow the transition."""
        if run.local_execution():
            self._check_transition(run, state.value)
        status = {"state": state.value} if message is None else {"state": state.value, "message": message}
        self.crud_processor.patch_context_entity(run, {"status": status})

    @staticmethod
    def _check_transition(run: Run, state: str | None) -> None:
        """Raise if a local run cannot go from its state to ``state``."""
        if state not in LOCAL_RUN_TRANSITIONS.get(run.status.state, frozenset()):
            raise EntityError(f"Local run {run.id} cannot go from {run.status.state} to {state}.")
