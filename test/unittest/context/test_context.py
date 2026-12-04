import contextvars
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.context.api as context_api
import digitalhub.context.context as context_module
import digitalhub.stores.session as session_module
from digitalhub.context.api import get_context, register_project
from digitalhub.context.context import Context
from digitalhub.entities._commons.enums import Relationship
from digitalhub.entities.project._base.entity import Project
from digitalhub.entities.project._base.processor import ProjectProcessor
from digitalhub.entities.run._base.entity import Run
from digitalhub.runtimes.enums import RuntimeEnvVar
from digitalhub.stores.session import ProjectSession, Session
from digitalhub.utils.exceptions import BackendError, ContextError, EntityNotExistsError


@pytest.fixture(autouse=True)
def no_local_run():
    """Start every test without a local run: the run state is kept by project name."""
    token = context_module._LOCAL_RUN_STATE.set(MappingProxyType({}))
    yield
    context_module._LOCAL_RUN_STATE.reset(token)


@pytest.fixture
def session(monkeypatch) -> Session:
    """Replace the process session with an empty one."""
    current = Session(transport=Mock(), identity=Mock())
    monkeypatch.setattr(session_module, "_session", current)
    return current


def _context() -> Context:
    return Context(ProjectSession("project"))


def _project(root: Path, config: dict | None = None) -> Project:
    return Project(
        name="project",
        kind="project",
        metadata=SimpleNamespace(),
        spec=SimpleNamespace(source=str(root), config=config or {}),
        status=SimpleNamespace(),
    )


def test_get_default_store_uses_project_configuration(monkeypatch) -> None:
    config = {"default_files_store": "s3://project-store"}
    context = SimpleNamespace(config=config)
    get_default_store_uri = Mock(return_value="s3://project-store")
    get_context = Mock(return_value=context)
    monkeypatch.setattr(context_api, "get_context", get_context)
    monkeypatch.setattr(context_api, "get_default_store_uri", get_default_store_uri)

    assert context_api.get_default_store("project") == "s3://project-store"
    get_context.assert_called_once_with("project")
    get_default_store_uri.assert_called_once_with(config)


def test_project_context_io_is_lazy(session, monkeypatch, tmp_path) -> None:
    root = tmp_path / "non-existent-dir-xyz"
    client = Mock()
    run = Mock(spec=Run, key="run-key", id="run-id")

    monkeypatch.setattr("digitalhub.context.context.resolve_client", Mock(return_value=client))
    monkeypatch.setattr(
        "digitalhub.context.context.entity_factory.build_entity_from_dict",
        Mock(return_value=run),
    )
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "run-123")

    project = _project(root)
    register_project(project)
    context = get_context("project")

    assert not root.exists()
    client.execute.assert_not_called()

    assert context.is_running
    client.execute.assert_called_once()
    assert context.run is run
    client.execute.assert_called_once()

    monkeypatch.setattr(ProjectProcessor, "_refresh_to_dict", Mock(return_value={"spec": {}}))
    monkeypatch.setattr(ProjectProcessor, "_get_entity_types", Mock(return_value=[]))
    project.export()

    assert root.is_dir()
    assert (root / "projects-project.yaml").is_file()


def test_registering_a_project_again_updates_its_data_and_keeps_the_run(session, tmp_path) -> None:
    register_project(_project(tmp_path / "old", {"profile": "old"}))
    context = get_context("project")
    run = SimpleNamespace(key="run-key", id="run-id")
    context.set_run(run)
    context.logged["artifact"] = "artifact-key"

    register_project(_project(tmp_path / "updated", {"profile": "new"}))

    assert context.config == {"profile": "new"}
    assert context.root == tmp_path / "updated"
    assert context.run is run
    assert context.logged == {"artifact": "artifact-key"}
    assert not (tmp_path / "updated").exists()


def test_missing_project_data_is_read_once_from_the_backend(session, monkeypatch, tmp_path) -> None:
    client = Mock()
    client.execute.return_value = {"name": "project", "kind": "project", "spec": {"source": str(tmp_path)}}
    monkeypatch.setattr(context_module, "resolve_client", Mock(return_value=client))

    context = get_context("project")
    client.execute.assert_not_called()

    assert context.root == tmp_path
    assert get_context("project").config == {}
    client.execute.assert_called_once()


def test_missing_project_raises_when_its_data_is_needed(session, monkeypatch) -> None:
    client = Mock()
    client.execute.side_effect = EntityNotExistsError("No such project.")
    monkeypatch.setattr(context_module, "resolve_client", Mock(return_value=client))

    context = get_context("project")

    with pytest.raises(ContextError, match="Project 'project' not found"):
        context.root  # noqa: B018


def test_register_entity_requires_an_active_run() -> None:
    context = _context()
    context.unset_run()
    entity = Mock()

    with pytest.raises(ContextError, match="active run"):
        context.register_entity(entity)

    entity.add_relationship.assert_not_called()
    assert context.logged == {}


def test_register_entity_records_producer_relationship() -> None:
    context = _context()
    context.set_run(SimpleNamespace(key="run-key", id="run-id"))
    entity = Mock(name="artifact")
    entity.name = "artifact"
    entity.key = "artifact-key"

    assert context.register_entity(entity) is entity

    entity.add_relationship.assert_called_once_with(Relationship.PRODUCEDBY.value, "run-key:run-id")
    assert context.logged == {"artifact": "artifact-key"}


def test_active_run_and_logged_entities_are_isolated_by_contextvars_context(monkeypatch) -> None:
    context = _context()
    monkeypatch.delenv(RuntimeEnvVar.RUN_ID.value, raising=False)
    first_run = SimpleNamespace(key="run-key", id="run-1")
    second_run = SimpleNamespace(key="run-key", id="run-2")

    def register(run: SimpleNamespace, name: str) -> None:
        context.set_run(run)
        entity = Mock()
        entity.name = name
        entity.key = f"{name}-key"
        context.register_entity(entity)

    first_context = contextvars.Context()
    second_context = contextvars.Context()
    first_context.run(register, first_run, "first")
    second_context.run(register, second_run, "second")

    assert first_context.run(lambda: (context.run, context.is_running, dict(context.logged))) == (
        first_run,
        True,
        {"first": "first-key"},
    )
    assert second_context.run(lambda: (context.run, context.is_running, dict(context.logged))) == (
        second_run,
        True,
        {"second": "second-key"},
    )

    first_context.run(context.unset_run)

    assert first_context.run(lambda: (context.run, context.is_running, dict(context.logged))) == (
        None,
        False,
        {},
    )
    assert second_context.run(lambda: context.run) is second_run


def test_context_run_id_fallback_is_restored_after_local_run(monkeypatch) -> None:
    context = _context()
    backend_run = SimpleNamespace(key="run-key", id="backend-run")
    local_run = SimpleNamespace(key="run-key", id="local-run")
    get_run = Mock(return_value=backend_run)
    monkeypatch.setattr(context, "_get_run", get_run)
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "backend-run")

    assert context.run is backend_run
    assert context.is_running
    context.logged["fallback-entry"] = "value"

    context.set_run(local_run)
    context.logged["local-entry"] = "value"
    assert context.run is local_run

    context.unset_run()
    assert context.run is backend_run
    assert context.is_running
    assert context.logged == {"fallback-entry": "value"}
    get_run.assert_called_once_with("backend-run")


def _context_with_run_id(monkeypatch, *outcomes) -> tuple[Context, Mock]:
    context = _context()
    get_run = Mock(side_effect=list(outcomes))
    monkeypatch.setattr(context, "_get_run", get_run)
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "backend-run")
    return context, get_run


def test_run_id_lookup_is_retried_after_a_backend_error(monkeypatch) -> None:
    # Any error used to end the search: the run, and with it the produced_by
    # relationship of every material logged later, was lost for the process.
    backend_run = SimpleNamespace(key="run-key", id="backend-run")
    context, get_run = _context_with_run_id(monkeypatch, BackendError("Backend error. Response: 503"), backend_run)

    assert context.run is None
    assert context.run is backend_run
    assert get_run.call_count == 2


def test_run_id_lookup_is_retried_after_a_connection_error(monkeypatch) -> None:
    backend_run = SimpleNamespace(key="run-key", id="backend-run")
    context, get_run = _context_with_run_id(monkeypatch, ConnectionError("unreachable"), backend_run)

    with pytest.raises(ConnectionError):
        context.run  # noqa: B018
    assert context.run is backend_run
    assert get_run.call_count == 2


def test_run_id_lookup_ends_when_the_run_does_not_exist(monkeypatch) -> None:
    context = _context()
    get_run = Mock(side_effect=EntityNotExistsError("No such run."))
    monkeypatch.setattr(context, "_get_run", get_run)
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "missing-run")

    assert context.run is None
    assert not context.is_running
    get_run.assert_called_once_with("missing-run")


def test_local_run_before_fallback_read_disables_late_run_id_lookup(monkeypatch) -> None:
    context = _context()
    local_run = SimpleNamespace(key="run-key", id="local-run")
    get_run = Mock()
    monkeypatch.setattr(context, "_get_run", get_run)
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "backend-run")

    context.set_run(local_run)
    context.unset_run()

    assert context.run is None
    assert not context.is_running
    get_run.assert_not_called()


def test_unset_before_fallback_read_disables_late_run_id_lookup(monkeypatch) -> None:
    context = _context()
    get_run = Mock()
    monkeypatch.setattr(context, "_get_run", get_run)
    monkeypatch.setenv(RuntimeEnvVar.RUN_ID.value, "backend-run")

    context.unset_run()

    assert context.run is None
    assert not context.is_running
    get_run.assert_not_called()


def test_run_state_uses_one_context_variable_for_all_contexts(monkeypatch) -> None:
    # One ContextVar per Context accumulated in every execution context that
    # set a run, since contextvars.Context keeps its variables alive.
    monkeypatch.delenv(RuntimeEnvVar.RUN_ID.value, raising=False)
    run = SimpleNamespace(key="run-key", id="run-id")

    def exercise() -> int:
        for _ in range(5):
            context = _context()
            context.set_run(run)
            context.unset_run()
        return len(contextvars.copy_context())

    assert contextvars.Context().run(exercise) <= 1


def test_contexts_of_a_project_share_its_local_run(session, monkeypatch) -> None:
    monkeypatch.delenv(RuntimeEnvVar.RUN_ID.value, raising=False)
    run = SimpleNamespace(key="run-key", id="run-id")

    get_context("project").set_run(run)

    assert get_context("project").run is run
    assert get_context("other").run is None
