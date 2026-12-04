# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.stores.session as session_module
from digitalhub.context.api import get_context, register_project
from digitalhub.stores.client.auth.client_configurator import ClientConfigurator
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialsVars
from digitalhub.stores.data.api import get_store
from digitalhub.stores.session import ProjectData, Session, get_session
from digitalhub.utils.generic_utils import list_enum

# Time other callers are given to overtake a paused first use. With the lock
# they stay blocked, so this only bounds the test; it never decides it.
OVERTAKE_WINDOW = 0.5
JOIN_TIMEOUT = 5

STORE_CREDENTIALS = {
    ConfigurationVars.S3_ENDPOINT_URL.value: "https://s3.example",
    CredentialsVars.S3_ACCESS_KEY_ID.value: "access",
    CredentialsVars.S3_SECRET_ACCESS_KEY.value: "secret",
}


def _identity() -> Mock:
    identity = Mock(spec=ClientConfigurator)
    identity.get_endpoint.return_value = "https://core.example"
    identity.authenticate.side_effect = lambda request: request
    identity.get_credentials_and_config.return_value = STORE_CREDENTIALS
    return identity


@pytest.fixture
def session(monkeypatch) -> Session:
    """Replace the process session with one on a fake transport and identity."""
    current = Session(transport=Mock(), identity=_identity())
    monkeypatch.setattr(session_module, "_session", current)
    return current


def _pause_first_call(factory: Callable) -> tuple[Callable, threading.Event, threading.Event, list]:
    """Wrap a factory so its first call waits until resumed; record every call."""
    paused = threading.Event()
    resume = threading.Event()
    calls: list = []

    def wrapper(*args, **kwargs):
        calls.append(args)
        if not paused.is_set():
            paused.set()
            resume.wait(JOIN_TIMEOUT)
        return factory(*args, **kwargs)

    return wrapper, paused, resume, calls


def _call_concurrently(target: Callable, paused: threading.Event, resume: threading.Event) -> list:
    with ThreadPoolExecutor(max_workers=8) as pool:
        first = pool.submit(target)
        assert paused.wait(JOIN_TIMEOUT)
        others = [pool.submit(target) for _ in range(7)]
        wait(others, timeout=OVERTAKE_WINDOW)
        resume.set()
        return [future.result(timeout=JOIN_TIMEOUT) for future in (first, *others)]


def test_get_session_builds_one_session_under_concurrent_first_use(monkeypatch) -> None:
    monkeypatch.setattr(session_module, "_session", None)
    factory, paused, resume, calls = _pause_first_call(lambda: Session(transport=Mock()))
    monkeypatch.setattr(session_module, "Session", factory)

    sessions = _call_concurrently(get_session, paused, resume)

    assert len(calls) == 1
    assert all(session is sessions[0] for session in sessions)


def test_dh_config_set_after_import_applies_to_the_session(monkeypatch, tmp_path) -> None:
    # The configuration was built when digitalhub was imported, so DH_CONFIG
    # set afterwards, for example in a notebook, was ignored, while the other
    # variables were read at use.
    for variable in [*list_enum(ConfigurationVars), *list_enum(CredentialsVars)]:
        monkeypatch.delenv(variable, raising=False)
    ini = tmp_path / "custom.ini"
    ini.write_text("[DEFAULT]\ncurrent_environment = test\n\n[test]\ndhcore_endpoint = http://core.test\n")
    monkeypatch.setattr(session_module, "_session", None)
    monkeypatch.setenv(ConfigurationVars.DH_CONFIG.value, str(ini))

    assert get_session().client().get_current_profile() == "test"


def test_first_client_is_built_once_under_concurrent_use(monkeypatch) -> None:
    factory, paused, resume, calls = _pause_first_call(lambda transport: _identity())
    monkeypatch.setattr(session_module, "ClientConfigurator", factory)
    session = Session(transport=Mock())

    clients = _call_concurrently(session.client, paused, resume)

    assert len(calls) == 1
    assert all(client is clients[0] for client in clients)


def test_set_current_profile_switches_the_identity_and_drops_project_sessions() -> None:
    identity = _identity()
    session = Session(transport=Mock(), identity=identity)
    project = session.project("demo")

    session.set_current_profile("other")

    identity.set_current_profile.assert_called_once_with("other")
    assert session.project("demo") is not project


def test_project_data_live_in_the_project_session(session, tmp_path) -> None:
    project = SimpleNamespace(name="demo", spec=SimpleNamespace(config={}, source=str(tmp_path)))

    register_project(project)

    assert get_context("demo").root == tmp_path
    assert session.project("demo").data == ProjectData({}, tmp_path)


def test_a_deleted_project_loses_its_project_session(session) -> None:
    project = session.project("demo")

    session.forget_project("demo")

    assert session.project("demo") is not project


def test_project_session_is_created_once_under_concurrent_use(monkeypatch) -> None:
    factory, paused, resume, calls = _pause_first_call(session_module.ProjectSession)
    monkeypatch.setattr(session_module, "ProjectSession", factory)
    session = Session(transport=Mock())

    projects = _call_concurrently(lambda: session.project("demo"), paused, resume)

    assert len(calls) == 1
    assert all(project is projects[0] for project in projects)


def test_stores_are_built_once_per_type_with_the_session_credentials(session) -> None:
    store = get_store("s3://bucket/key", "demo")

    assert store.get_credentials(lowercase_keys=False)[CredentialsVars.S3_ACCESS_KEY_ID.value] == "access"
    assert get_store("s3://bucket/other") is store
    assert session.store("s3://bucket/key") is store


def test_store_credentials_refresh_through_the_user_identity() -> None:
    identity = _identity()
    identity.evaluate_refresh.return_value = True
    session = Session(transport=Mock(), identity=identity)

    assert session.store_credentials("demo").refresh() is True
    identity.evaluate_refresh.assert_called_once_with(check_token_validity=True)
