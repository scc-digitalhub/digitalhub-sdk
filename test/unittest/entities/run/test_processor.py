# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import logging
from threading import current_thread
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

import digitalhub.entities.run._base.polling as polling_module
import digitalhub.entities.run._base.processor as run_processor_module
from digitalhub.entities._commons.enums import State
from digitalhub.entities.log._base.entity import Log
from digitalhub.entities.run._base.processor import RunProcessor
from digitalhub.entities.run._base.serve_processor import RunServeProcessor
from digitalhub.entities.run._base.spec import RunSpecFunction, RunSpecWorkflow
from digitalhub.entities.run._base.status import RunStatus, RunStatusWorkflow, WorkflowStep
from digitalhub.utils.exceptions import BackendError, BuilderError, EntityError
from digitalhub.utils.generic_utils import encode_string


def _context(name: str = "project") -> SimpleNamespace:
    return SimpleNamespace(name=name)


def _executable() -> Mock:
    executable = Mock()
    executable.ENTITY_TYPE = "function"
    executable.name = "function"
    executable.project = "project"
    executable.to_dict.return_value = {"kind": "function"}
    return executable


def _waiting_run(monkeypatch, action: str = "job", spec=None, **status) -> SimpleNamespace:
    """Run of the given action, still running unless ``status`` says otherwise."""
    monkeypatch.setattr(
        run_processor_module.entity_factory,
        "get_action_from_task_kind",
        Mock(return_value=action),
    )
    return SimpleNamespace(
        id="run-id",
        kind=f"function+{action}:run",
        spec=SimpleNamespace(task=f"function+{action}://project/function:function-id") if spec is None else spec,
        status=RunStatus(**{"state": State.RUNNING.value, **status}),
    )


def _fake_patch(run, payload: dict):
    """Fake Core PATCH: merge the status of ``payload`` into ``run``, as the stored state does."""
    for key, value in payload.get("status", {}).items():
        setattr(run.status, key, value)
    return run


def _use_runtime(monkeypatch, runtime) -> None:
    builder = Mock()
    builder.build.return_value = runtime
    monkeypatch.setattr(run_processor_module.registry, "get_runtime_builder", Mock(return_value=builder))


def test_execute_builds_and_runs_local_run_in_caller_thread() -> None:
    processor = RunProcessor(Mock())
    run = Mock()
    run.local_execution.return_value = True
    processor.build = Mock()
    processor.run = Mock(side_effect=lambda _run: current_thread())
    processor.wait = Mock()

    result = processor.execute(run, wait=True)

    assert result is current_thread()
    processor.build.assert_called_once_with(run)
    processor.run.assert_called_once_with(run)
    processor.wait.assert_not_called()


def test_execute_returns_backend_run_without_waiting() -> None:
    processor = RunProcessor(Mock())
    run = Mock()
    run.local_execution.return_value = False
    processor.build = Mock()
    processor.run = Mock()
    processor.wait = Mock()

    assert processor.execute(run) is run

    processor.build.assert_not_called()
    processor.run.assert_not_called()
    processor.wait.assert_not_called()


def test_execute_waits_for_backend_run_when_requested() -> None:
    processor = RunProcessor(Mock())
    run = Mock()
    run.local_execution.return_value = False
    waited_run = Mock()
    processor.wait = Mock(return_value=waited_run)

    assert processor.execute(run, wait=True, log_info=False) is waited_run

    processor.wait.assert_called_once_with(run, log_info=False)


def test_build_only_moves_the_run_to_built_and_core_builds_the_spec(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    built = {"task": "task://project/task-id", "function": "function-ref", "source": {"code": "..."}}

    def core_patch(run, payload):
        _fake_patch(run, payload)
        run.spec = built
        return run

    processor.crud_processor.patch_context_entity = Mock(side_effect=core_patch)
    get_runtime_builder = Mock()
    monkeypatch.setattr(run_processor_module.registry, "get_runtime_builder", get_runtime_builder)
    run = SimpleNamespace(
        id="run-id",
        kind="python+job:run",
        spec={"task": "task://project/task-id"},
        status=SimpleNamespace(state=State.CREATED.value),
        local_execution=Mock(return_value=True),
    )

    processor.build(run)

    assert run.status.state == State.BUILT.value
    assert run.spec == built
    processor.crud_processor.patch_context_entity.assert_called_once_with(run, {"status": {"state": "BUILT"}})
    processor.crud_processor.read_context_entity.assert_not_called()
    get_runtime_builder.assert_called_once_with("python+job:run")
    get_runtime_builder.return_value.build.assert_not_called()


@pytest.mark.parametrize("local_execution", [True, False])
@pytest.mark.parametrize("method", ["build", "run"])
def test_a_run_without_runtime_raises_before_any_request(monkeypatch, method: str, local_execution: bool) -> None:
    monkeypatch.setattr(
        run_processor_module.registry, "get_runtime_builder", Mock(side_effect=BuilderError("only in Core"))
    )
    processor = RunProcessor(Mock())
    run = SimpleNamespace(
        id="run-id",
        kind="container+job:run",
        status=SimpleNamespace(state=State.CREATED.value),
        local_execution=Mock(return_value=local_execution),
        _setup_execution=Mock(),
        _context=Mock(),
    )

    with pytest.raises(BuilderError, match="only in Core"):
        getattr(processor, method)(run)

    assert processor.crud_processor.method_calls == []
    run._setup_execution.assert_not_called()
    run._context.assert_not_called()


def test_wait_returns_without_sleep_for_terminal_state(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.refresh_context_entity = Mock(
        side_effect=lambda run: setattr(run.status, "state", State.COMPLETED.value)
    )
    run = _waiting_run(monkeypatch)
    sleep = Mock()
    clock_values = iter([10.0, 10.25])
    monkeypatch.setattr(
        polling_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(clock_values), sleep=sleep),
    )

    assert processor.wait(run, log_info=False) is run

    processor.crud_processor.refresh_context_entity.assert_called_once_with(run)
    sleep.assert_not_called()


def _through_states(*states: str):
    """Fake refresh that moves the run to the next of ``states`` at each poll."""
    values = iter(states)
    return lambda run: setattr(run.status, "state", next(values))


def _wait_with_log(monkeypatch, caplog, states: list[str], clock: list[float], log_info: bool = True) -> list[str]:
    processor = RunProcessor(Mock())
    processor.crud_processor.refresh_context_entity = Mock(side_effect=_through_states(*states))
    run = _waiting_run(monkeypatch)
    clock_values = iter(clock)
    monkeypatch.setattr(
        polling_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(clock_values), sleep=Mock()),
    )
    with caplog.at_level(logging.INFO, logger=polling_module.logger.name):
        processor.wait(run, log_info=log_info)
    return caplog.messages


def test_wait_logs_the_start_each_state_change_and_the_end(monkeypatch, caplog) -> None:
    states = [State.READY.value, State.RUNNING.value, State.RUNNING.value, State.COMPLETED.value]

    messages = _wait_with_log(monkeypatch, caplog, states, [0.0, 0.0, 5.0, 10.0, 133.4])

    assert messages == [
        "Waiting for run run-id (function+job:run) to finish, state READY.",
        "Run run-id is RUNNING.",
        "Run run-id COMPLETED in 2m13s.",
    ]


def _wait_through(monkeypatch, caplog, statuses: list, clock: list[float], spec=None) -> list[str]:
    """Wait for a run whose refresh gives the next of ``statuses`` at each poll, and return the log."""
    values = iter(statuses)
    processor = RunProcessor(Mock())
    processor.crud_processor.refresh_context_entity = Mock(side_effect=lambda run: setattr(run, "status", next(values)))
    run = _waiting_run(monkeypatch, spec=spec)
    clock_values = iter(clock)
    monkeypatch.setattr(
        polling_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(clock_values), sleep=Mock()),
    )
    with caplog.at_level(logging.INFO, logger=polling_module.logger.name):
        processor.wait(run)
    return caplog.messages


@pytest.mark.parametrize(
    ("spec", "named"),
    [
        (
            RunSpecFunction(task="python+job://project/task-id", function="python://project/train-model:function-id"),
            "train-model",
        ),
        (
            RunSpecWorkflow(task="hera+pipeline://project/task-id", workflow="hera://project/pipeline:workflow-id"),
            "pipeline",
        ),
    ],
)
def test_wait_names_the_function_or_workflow_of_the_run(monkeypatch, caplog, spec, named) -> None:
    statuses = [RunStatus(state=State.READY.value), RunStatus(state=State.COMPLETED.value)]

    messages = _wait_through(monkeypatch, caplog, statuses, [0.0, 0.0, 5.0], spec=spec)

    assert messages[0] == f"Waiting for run run-id ({named}, function+job:run) to finish, state READY."


def _pod(conditions: list[dict] | None = None, waiting: list[dict] | None = None) -> dict:
    """Pod as Core writes it in ``status.k8s``: Kubernetes fields in camelCase, empty ones left out."""
    pod_status: dict = {"phase": "Pending"}
    if conditions:
        pod_status["conditions"] = conditions
    if waiting:
        pod_status["containerStatuses"] = [{"name": "main", "state": {"waiting": reason}} for reason in waiting]
    return {"metadata": {"name": "pod"}, "status": pod_status}


def test_wait_tells_why_the_pods_of_the_run_wait(monkeypatch, caplog) -> None:
    unschedulable = {
        "type": "PodScheduled",
        "status": "False",
        "reason": "Unschedulable",
        "message": "0/4 nodes are available: 4 Insufficient nvidia.com/gpu.",
    }
    scheduled = {"type": "PodScheduled", "status": "True"}
    creating = {"reason": "ContainerCreating"}
    backoff = {"reason": "ImagePullBackOff", "message": 'Back-off pulling image "repo/image:1"'}
    running = {"phase": "Running", "containerStatuses": [{"name": "main", "state": {"running": {}}}]}
    statuses = [
        RunStatus(state=State.PENDING.value, k8s={"pods": [_pod(conditions=[unschedulable])]}),
        RunStatus(state=State.PENDING.value, k8s={"pods": [_pod(conditions=[unschedulable])]}),
        RunStatus(
            state=State.PENDING.value,
            k8s={"pods": [_pod([scheduled], [creating]), _pod([scheduled], [creating])]},
        ),
        RunStatus(state=State.PENDING.value, k8s={"pods": [_pod([scheduled], [backoff])]}),
        RunStatus(state=State.RUNNING.value, k8s={"pods": [{"status": running}]}),
        RunStatus(state=State.COMPLETED.value, k8s={"pods": [{"status": running}]}),
    ]

    messages = _wait_through(monkeypatch, caplog, statuses, [0.0, 0.0, 5.0, 10.0, 15.0, 20.0, 25.0])

    assert messages == [
        (
            "Waiting for run run-id (function+job:run) to finish, state PENDING: "
            "0/4 nodes are available: 4 Insufficient nvidia.com/gpu."
        ),
        "Run run-id is PENDING: ContainerCreating.",
        'Run run-id is PENDING: ImagePullBackOff, Back-off pulling image "repo/image:1".',
        "Run run-id is RUNNING.",
        "Run run-id COMPLETED in 0m25s.",
    ]


def test_wait_ends_a_failed_run_with_its_message(monkeypatch, caplog) -> None:
    statuses = [
        RunStatus(state=State.RUNNING.value),
        RunStatus(state=State.ERROR.value, message="Container error: exit code: 1, reason: Error, "),
    ]

    messages = _wait_through(monkeypatch, caplog, statuses, [0.0, 0.0, 30.0])

    assert messages[-1] == "Run run-id ERROR in 0m30s: Container error: exit code: 1, reason: Error."


class _StatusWithSteps(RunStatusWorkflow):
    step_states: dict[str, WorkflowStep]

    def steps(self) -> dict[str, WorkflowStep]:
        return self.step_states


def test_wait_logs_each_step_of_a_workflow_run_and_sums_them_up_at_the_end(monkeypatch, caplog) -> None:
    download = "download-data (job)"
    spire = "process-spire (job)"
    statuses = [
        _StatusWithSteps(state=State.RUNNING.value, step_states={download: WorkflowStep("Pending")}),
        _StatusWithSteps(state=State.RUNNING.value, step_states={download: WorkflowStep("Running")}),
        _StatusWithSteps(state=State.RUNNING.value, step_states={download: WorkflowStep("Running")}),
        _StatusWithSteps(
            state=State.RUNNING.value,
            step_states={download: WorkflowStep("Succeeded", 62.0, "0"), spire: WorkflowStep("Running")},
        ),
        _StatusWithSteps(
            state=State.COMPLETED.value,
            step_states={download: WorkflowStep("Succeeded", 62.0, "0"), spire: WorkflowStep("Failed", 30.4, "1")},
        ),
    ]

    messages = _wait_through(monkeypatch, caplog, statuses, [0.0, 0.0, 5.0, 10.0, 15.0, 133.4])

    assert messages == [
        "Waiting for run run-id (function+job:run) to finish, state RUNNING.",
        "Step download-data (job) is Pending.",
        "Step download-data (job) is Running.",
        "Step download-data (job) Succeeded in 1m02s.",
        "Step process-spire (job) is Running.",
        "Step process-spire (job) Failed in 0m30s, exit code 1.",
        (
            "Run run-id COMPLETED in 2m13s.\n"
            "  download-data (job)  Succeeded  1m02s\n"
            "  process-spire (job)  Failed     0m30s  exit code 1"
        ),
    ]


def test_wait_logs_only_the_end_of_a_run_already_finished(monkeypatch, caplog) -> None:
    messages = _wait_with_log(monkeypatch, caplog, [State.ERROR.value], [10.0, 10.25])

    assert messages == ["Run run-id ERROR in 0m00s."]


def test_wait_without_log_info_logs_nothing(monkeypatch, caplog) -> None:
    states = [State.READY.value, State.COMPLETED.value]

    messages = _wait_with_log(monkeypatch, caplog, states, [0.0, 0.0, 5.0], log_info=False)

    assert messages == []


def test_wait_sleeps_only_between_polls_and_times_out(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.refresh_context_entity = Mock()
    run = _waiting_run(monkeypatch)
    sleep = Mock()
    clock_values = iter([0.0, 0.0, 1.0, 2.0])
    monkeypatch.setattr(
        polling_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(clock_values), sleep=sleep),
    )

    with pytest.raises(TimeoutError, match="Run run-id did not finish within 2s"):
        processor.wait(run, log_info=False, timeout=2, poll_interval=1)

    assert processor.crud_processor.refresh_context_entity.call_count == 3
    assert sleep.call_args_list == [call(1), call(1)]


def test_wait_limits_sleep_to_remaining_timeout(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.refresh_context_entity = Mock()
    run = _waiting_run(monkeypatch)
    sleep = Mock()
    clock_values = iter([0.0, 0.0, 1.0, 1.5])
    monkeypatch.setattr(
        polling_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(clock_values), sleep=sleep),
    )

    with pytest.raises(TimeoutError):
        processor.wait(run, log_info=False, timeout=1.5, poll_interval=1)

    assert sleep.call_args_list == [call(1), call(0.5)]


@pytest.mark.parametrize(
    ("timeout", "poll_interval"),
    [(-1, 1), (None, 0)],
)
def test_wait_rejects_invalid_timing_values(monkeypatch, timeout, poll_interval) -> None:
    processor = RunProcessor(Mock())
    run = _waiting_run(monkeypatch)

    with pytest.raises(ValueError):
        processor.wait(run, timeout=timeout, poll_interval=poll_interval)

    processor.crud_processor.refresh_context_entity.assert_not_called()


def test_wait_hands_a_serve_run_to_the_serve_processor(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    run = _waiting_run(monkeypatch, action="serve")
    serve_wait = Mock(return_value=run)
    monkeypatch.setattr(RunServeProcessor, "wait", serve_wait)

    assert processor.wait(run, log_info=False, timeout=3, poll_interval=1) is run

    serve_wait.assert_called_once_with(run, log_info=False, timeout=3, poll_interval=1)
    processor.crud_processor.refresh_context_entity.assert_not_called()


def test_build_of_a_local_run_starts_only_from_created(monkeypatch) -> None:
    _use_runtime(monkeypatch, Mock())
    processor = RunProcessor(Mock())
    run = SimpleNamespace(
        id="run-id",
        kind="python+job:run",
        status=SimpleNamespace(state=State.COMPLETED.value),
        local_execution=Mock(return_value=True),
    )

    with pytest.raises(EntityError, match="cannot go from COMPLETED to BUILT"):
        processor.build(run)

    processor.crud_processor.patch_context_entity.assert_not_called()


def test_run_marks_a_local_run_as_error_when_setup_fails(monkeypatch) -> None:
    _use_runtime(monkeypatch, Mock())
    processor = RunProcessor(Mock())
    processor.crud_processor.patch_context_entity = Mock(side_effect=_fake_patch)
    processor.start_execution = Mock()
    processor.end_execution = Mock()
    run = SimpleNamespace(
        id="run-id",
        kind="python+job:run",
        status=SimpleNamespace(state=State.RUNNING.value, message=None),
        local_execution=Mock(return_value=True),
        _setup_execution=Mock(side_effect=RuntimeError("setup failed")),
    )

    with pytest.raises(RuntimeError, match="setup failed"):
        processor.run(run)

    processor.end_execution.assert_called_once_with(run)
    assert run.status.state == State.ERROR.value
    assert run.status.message == "setup failed"
    processor.crud_processor.patch_context_entity.assert_called_once_with(
        run, {"status": {"state": "ERROR", "message": "setup failed"}}
    )


def test_run_ends_execution_when_runtime_fails(monkeypatch) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.patch_context_entity = Mock(side_effect=_fake_patch)
    processor.start_execution = Mock()
    processor.end_execution = Mock()
    run = SimpleNamespace(
        id="run-id",
        kind="python+run",
        project="project",
        status=SimpleNamespace(state=State.RUNNING.value, message=None),
        _setup_execution=Mock(),
        local_execution=Mock(return_value=True),
        to_dict=Mock(return_value={}),
    )
    runtime = Mock()
    runtime.run.side_effect = RuntimeError("runtime failed")
    _use_runtime(monkeypatch, runtime)

    with pytest.raises(RuntimeError, match="runtime failed"):
        processor.run(run)

    processor.end_execution.assert_called_once_with(run)
    assert run.status.state == State.ERROR.value
    assert run.status.message == "runtime failed"


def _running_local_run() -> SimpleNamespace:
    return SimpleNamespace(
        id="run-id",
        kind="python+run",
        project="project",
        status=SimpleNamespace(state=State.RUNNING.value, message=None),
        _setup_execution=Mock(),
        local_execution=Mock(return_value=True),
        to_dict=Mock(return_value={}),
    )


def _processor_with_runtime(monkeypatch, runtime_run: Mock, patch=_fake_patch) -> RunProcessor:
    processor = RunProcessor(Mock())
    processor.crud_processor.patch_context_entity = Mock(side_effect=patch)
    processor.start_execution = Mock()
    processor.end_execution = Mock()
    runtime = Mock()
    runtime.run = runtime_run
    _use_runtime(monkeypatch, runtime)
    return processor


def test_run_marks_a_local_run_as_error_when_interrupted(monkeypatch) -> None:
    processor = _processor_with_runtime(monkeypatch, Mock(side_effect=KeyboardInterrupt))
    run = _running_local_run()

    with pytest.raises(KeyboardInterrupt):
        processor.run(run)

    processor.end_execution.assert_called_once_with(run)
    assert run.status.state == State.ERROR.value
    assert run.status.message == "KeyboardInterrupt"


def test_run_marks_a_local_run_as_error_when_the_runtime_returns_no_state(monkeypatch) -> None:
    processor = _processor_with_runtime(monkeypatch, Mock(return_value={"results": {"x": 1}}))
    run = _running_local_run()

    with pytest.raises(EntityError, match="cannot go from RUNNING to None"):
        processor.run(run)

    assert run.status.state == State.ERROR.value


def test_run_marks_a_local_run_as_error_when_the_final_status_is_rejected(monkeypatch) -> None:
    def reject_completed(run, payload: dict):
        if payload["status"]["state"] == State.COMPLETED.value:
            raise BackendError("rejected")
        return _fake_patch(run, payload)

    processor = _processor_with_runtime(
        monkeypatch, Mock(return_value={"state": State.COMPLETED.value}), patch=reject_completed
    )
    run = _running_local_run()

    with pytest.raises(BackendError, match="rejected"):
        processor.run(run)

    assert run.status.state == State.ERROR.value
    assert run.status.message == "rejected"


def test_run_raises_the_run_error_when_the_error_state_cannot_be_saved(monkeypatch) -> None:
    processor = _processor_with_runtime(
        monkeypatch, Mock(side_effect=RuntimeError("runtime failed")), patch=Mock(side_effect=ConnectionError("down"))
    )
    run = _running_local_run()

    with pytest.raises(RuntimeError, match="runtime failed"):
        processor.run(run)

    processor.end_execution.assert_called_once_with(run)


@pytest.mark.parametrize("state", [State.CREATED.value, State.STOPPED.value, State.COMPLETED.value])
def test_start_execution_validates_state_before_registration(state: str) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.update_context_entity = Mock()
    context = Mock()
    run = SimpleNamespace(
        id="run-id",
        status=SimpleNamespace(state=state),
        local_execution=Mock(return_value=True),
        _context=Mock(return_value=context),
    )

    with pytest.raises(EntityError, match=f"cannot go from {state} to READY"):
        processor.start_execution(run)

    context.set_run.assert_not_called()
    processor.crud_processor.patch_context_entity.assert_not_called()


def test_start_execution_rolls_back_registration() -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.patch_context_entity = Mock(side_effect=RuntimeError("patch failed"))
    context = Mock()
    run = SimpleNamespace(
        id="run-id",
        status=SimpleNamespace(state=State.BUILT.value),
        local_execution=Mock(return_value=True),
        _context=Mock(return_value=context),
    )

    with pytest.raises(RuntimeError, match="patch failed"):
        processor.start_execution(run)

    context.set_run.assert_called_once_with(run)
    context.unset_run.assert_called_once_with()


@pytest.mark.parametrize(
    ("local_execution", "expected_state"),
    [
        (False, State.RUNNING.value),
        (True, State.COMPLETED.value),
    ],
)
def test_run_state_precedence(monkeypatch, local_execution: bool, expected_state: str) -> None:
    processor = RunProcessor(Mock())
    processor.crud_processor.patch_context_entity = Mock(side_effect=_fake_patch)
    processor.start_execution = Mock()
    processor.end_execution = Mock()
    run = SimpleNamespace(
        id="run-id",
        kind="python+run",
        project="project",
        status=SimpleNamespace(state=State.RUNNING.value),
        _setup_execution=Mock(),
        local_execution=Mock(return_value=local_execution),
        to_dict=Mock(return_value={}),
    )
    runtime = Mock()
    runtime.run.return_value = {"state": State.COMPLETED.value, "results": {"x": 1}}
    _use_runtime(monkeypatch, runtime)

    result = processor.run(run)

    assert result is run
    sent = {"state": expected_state, "results": {"x": 1}} if local_execution else {"results": {"x": 1}}
    processor.crud_processor.patch_context_entity.assert_called_once_with(run, {"status": sent})
    assert run.status.state == expected_state


def test_read_logs_builds_logs_and_decodes_content(monkeypatch) -> None:
    client = Mock()
    context = SimpleNamespace(client=client)
    logs = [
        {
            "project": "project",
            "name": "run-log",
            "id": "log-id",
            "spec": {"run": "run-id"},
            "content": encode_string("run finished"),
        },
        {
            "project": "project",
            "name": "other-log",
            "id": "other-id",
            "spec": {"run": "run-id"},
        },
    ]
    client.get.return_value = logs
    monkeypatch.setattr(run_processor_module, "resolve_client", Mock(return_value=context.client))
    run = SimpleNamespace(project="project", ENTITY_TYPE="run", id="run-id")

    processor = RunProcessor(Mock())
    result = processor.read_logs(run, as_entity=True, state="READY")

    assert all(isinstance(log, Log) for log in result)
    assert [log.kind for log in result] == ["log", "log"]
    assert [log.text for log in result] == ["run finished", None]
    client.get.assert_called_once_with("/api/v1/-/project/runs/run-id/logs", params={"state": "READY"})

    client.reset_mock()
    client.get.return_value = [
        {
            "project": "project",
            "name": "text-log",
            "id": "text-log-id",
            "spec": {"run": "run-id"},
            "content": encode_string("text output"),
        }
    ]

    assert processor.read_logs(run) == ["text output"]
