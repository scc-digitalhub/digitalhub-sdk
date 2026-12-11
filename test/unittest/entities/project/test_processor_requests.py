# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import digitalhub.entities.project._base.processor as processor_module
from digitalhub.entities.project._base.processor import ProjectProcessor


def _project(payload: dict) -> Mock:
    project = Mock(ENTITY_TYPE="project")
    project.name = "demo"
    project.to_dict.return_value = payload
    return project


def _processor() -> ProjectProcessor:
    processor = ProjectProcessor(Mock())
    processor._registered = Mock(return_value="registered")
    return processor


def test_create_project_entity_posts_the_project(monkeypatch) -> None:
    client = Mock()
    client.post.return_value = {"id": "project-id"}
    monkeypatch.setattr(processor_module, "resolve_client", Mock(return_value=client))
    project = _project({"name": "demo"})
    processor = _processor()

    assert processor.create_project_entity(project) is project

    client.post.assert_called_once_with("/api/v1/projects", payload={"name": "demo"})
    processor._registered.assert_called_once_with({"id": "project-id"})
    project._update_attributes.assert_called_once_with("registered")


def test_read_project_entity_gets_the_project(monkeypatch) -> None:
    client = Mock()
    client.get.return_value = {"name": "demo"}
    monkeypatch.setattr(processor_module, "resolve_client", Mock(return_value=client))
    processor = _processor()

    assert processor.read_project_entity("demo") == "registered"

    client.get.assert_called_once_with("/api/v1/projects/demo")
    processor._registered.assert_called_once_with({"name": "demo"})


def test_list_project_entities_reads_every_page(monkeypatch) -> None:
    client = Mock()
    client.list.return_value = [{"name": "demo"}]
    monkeypatch.setattr(processor_module, "resolve_client", Mock(return_value=client))
    project = Mock(ENTITY_TYPE="project")
    build_entity = Mock(return_value=project)
    monkeypatch.setattr(processor_module.entity_factory, "build_entity_from_dict", build_entity)

    assert ProjectProcessor(Mock()).list_project_entities() == [project]

    client.list.assert_called_once_with("/api/v1/projects")
    build_entity.assert_called_once_with({"name": "demo"})


def test_update_project_entity_puts_the_project(monkeypatch) -> None:
    client = Mock()
    client.put.return_value = {"name": "updated"}
    monkeypatch.setattr(processor_module, "resolve_client", Mock(return_value=client))
    project = _project({"name": "updated"})
    processor = _processor()

    assert processor.update_project_entity(project) is project

    client.put.assert_called_once_with("/api/v1/projects/demo", payload={"name": "updated", "extensions": None})
    processor._registered.assert_called_once_with({"name": "updated"})
    project._update_attributes.assert_called_once_with("registered")


def test_delete_project_entity_sends_cascade(monkeypatch) -> None:
    client = Mock()
    client.delete.return_value = {"deleted": True}
    monkeypatch.setattr(processor_module, "resolve_client", Mock(return_value=client))
    session = Mock()
    monkeypatch.setattr(processor_module, "get_session", Mock(return_value=session))

    result = ProjectProcessor(Mock()).delete_project_entity("demo", cascade=True)

    assert result == {"deleted": True}
    client.delete.assert_called_once_with("/api/v1/projects/demo", params={"cascade": "true"})
    session.forget_project.assert_called_once_with("demo")
