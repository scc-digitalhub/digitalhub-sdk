# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from requests import Response

import digitalhub.context.context as context_module
import digitalhub.stores.session as session_module
from digitalhub.context.api import register_project
from digitalhub.context.context import Context
from digitalhub.entities._processors.context.control import ContextEntityControlProcessor
from digitalhub.entities.project._base.entity import Project
from digitalhub.entities.project._base.processor import ProjectProcessor
from digitalhub.stores.session import ProjectSession, Session


def _response() -> Response:
    response = Response()
    response.status_code = 200
    response.url = "https://core.example/api"
    response.headers = {}
    response._content = b"{}"
    return response


def _install_session(monkeypatch) -> Session:
    """Replace the process session with one on a recording transport and an identity without credentials."""
    transport = Mock()
    transport.send.side_effect = lambda *args, **kwargs: _response()
    identity = Mock()
    identity.get_endpoint.return_value = "https://core.example"
    identity.authenticate.return_value = {}
    current = Session(transport=transport, identity=identity)
    monkeypatch.setattr(session_module, "_session", current)
    return current


@pytest.fixture
def session(monkeypatch) -> Session:
    return _install_session(monkeypatch)


def _project(tmp_path) -> Project:
    return Project(
        name="demo",
        kind="project",
        metadata=SimpleNamespace(),
        spec=SimpleNamespace(source=str(tmp_path), config={}),
        status=SimpleNamespace(),
    )


def _registered_project(tmp_path) -> Project:
    """A project whose data are kept, as after reading it from the backend."""
    project = _project(tmp_path)
    register_project(project)
    return project


def _context() -> Context:
    return Context(ProjectSession("demo"))


def test_project_construction_does_not_build_a_client(session, monkeypatch, tmp_path) -> None:
    client = Mock(wraps=session.client)
    monkeypatch.setattr(session, "client", client)

    _project(tmp_path)

    client.assert_not_called()


def test_operations_use_the_client_of_the_current_session(session, monkeypatch, tmp_path) -> None:
    # Before the fix contexts kept the client copied in Project.__init__, so
    # after the client changed project operations used the new client
    # while context entity operations kept using the old one.
    _registered_project(tmp_path)

    ProjectProcessor().delete_project_entity("demo", clean_context=False)
    ContextEntityControlProcessor().stop_entity(SimpleNamespace(project="demo", ENTITY_TYPE="run", id="run-id"))

    current = _install_session(monkeypatch)

    ProjectProcessor().delete_project_entity("demo", clean_context=False)
    ContextEntityControlProcessor().stop_entity(SimpleNamespace(project="demo", ENTITY_TYPE="run", id="run-id"))

    assert session._transport.send.call_count == 2
    assert current._transport.send.call_count == 2


def test_context_resolves_the_client_for_its_project(monkeypatch, tmp_path) -> None:
    client = Mock()
    resolve_client = Mock(return_value=client)
    monkeypatch.setattr(context_module, "resolve_client", resolve_client)

    assert _context().client is client
    resolve_client.assert_called_once_with("demo")
