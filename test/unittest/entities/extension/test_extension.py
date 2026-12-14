# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import logging
from unittest.mock import Mock

import pytest

import digitalhub.entities._processors.context.crud as crud_module
import digitalhub.entities.extension._base.processor as extension_processor_module
import digitalhub.entities.project._base.processor as project_processor_module
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities.extension._base.entity import Extension
from digitalhub.entities.project._base.processor import ProjectProcessor
from digitalhub.factory.entity import entity_factory
from digitalhub.utils.exceptions import EntityError

FOLDER = "s3://bucket/p/function/fn/fn-id/extensions/bandit/"


def _client(monkeypatch) -> Mock:
    """A client that stores what it receives, for the entity and the extension requests."""
    client = Mock()
    client.post.side_effect = lambda path, payload, **kwargs: payload
    client.put.side_effect = lambda path, payload: payload
    for module in (crud_module, extension_processor_module, project_processor_module):
        monkeypatch.setattr(module, "resolve_client", Mock(return_value=client))
    return client


def _stored_extension(extension_id: str = "e1", name: str = "bandit", kind: str = "security-report") -> dict:
    return {
        "id": extension_id,
        "name": name,
        "kind": kind,
        "project": "p",
        "parent": "custom://p/fn:fn-id",
        "key": f"store://p/extension/{kind}/{name}:{extension_id}",
        "spec": {"analyzer": "bandit"},
        "status": {"state": "CREATED"},
    }


def _function(extensions: list[dict] | None = None):
    obj = {
        "project": "p",
        "kind": "custom",
        "name": "fn",
        "id": "fn-id",
        "metadata": {"project": "p"},
        "spec": {},
        "status": {"state": "CREATED"},
    }
    if extensions is not None:
        obj["extensions"] = extensions
    return entity_factory.build_entity_from_dict(obj, entity_type="function")


def _artifact(extensions: list[dict]):
    return entity_factory.build_entity_from_params(
        entity_type="artifact",
        project="p",
        name="data",
        kind="artifact",
        path="s3://bucket/data.csv",
        extensions=extensions,
    )


def test_extensions_given_at_creation_go_to_core_with_the_other_fields_in_the_spec(monkeypatch) -> None:
    client = _client(monkeypatch)
    artifact = _artifact(
        [
            {"kind": "model-compliance", "name": "compliance", "objectives": []},
            {"kind": "autoscaler", "auto_stop": 3600},
        ]
    )

    ContextEntityCRUDProcessor().create_context_entity(artifact)

    compliance, autoscaler = client.post.call_args.kwargs["payload"]["extensions"]
    parent = f"artifact://p/data:{artifact.id}"
    assert compliance == {
        "id": compliance["id"],
        "name": "compliance",
        "kind": "model-compliance",
        "project": "p",
        "parent": parent,
        "spec": {"objectives": []},
    }
    assert autoscaler == {
        "id": autoscaler["id"],
        "kind": "autoscaler",
        "project": "p",
        "parent": parent,
        "spec": {"auto_stop": 3600},
    }
    assert [type(extension) for extension in artifact.extensions] == [Extension, Extension]
    assert artifact.extensions[1].spec.to_dict() == {"auto_stop": 3600}


def test_extensions_core_does_not_create_are_reported(monkeypatch, caplog) -> None:
    client = _client(monkeypatch)
    client.post.side_effect = lambda path, payload: {**payload, "extensions": payload["extensions"][:1]}
    artifact = _artifact([{"kind": "autoscaler", "name": "stop"}, {"kind": "unknown", "name": "lost"}])

    with caplog.at_level(logging.WARNING, logger=crud_module.logger.name):
        ContextEntityCRUDProcessor().create_context_entity(artifact)

    assert [extension.name for extension in artifact.extensions] == ["stop"]
    assert "lost" in caplog.text
    assert "stop" not in caplog.text


def test_a_project_reports_the_extensions_core_does_not_create(monkeypatch, caplog) -> None:
    client = _client(monkeypatch)
    client.post.side_effect = lambda path, payload, **kwargs: {**payload, "extensions": []}
    monkeypatch.setattr(
        ProjectProcessor, "_registered", lambda self, stored: entity_factory.build_entity_from_dict(stored)
    )
    project = entity_factory.build_entity_from_params(
        name="demo", kind="project", extensions=[{"kind": "project-compliance", "name": "lost"}]
    )

    with caplog.at_level(logging.WARNING, logger=crud_module.logger.name):
        ProjectProcessor().create_project_entity(project)

    assert "lost" in caplog.text


def test_extensions_read_from_core_are_entities(monkeypatch) -> None:
    function = _function([_stored_extension()])

    (extension,) = function.extensions
    assert extension.id == "e1"
    assert extension.name == "bandit"
    assert extension.kind == "security-report"
    assert extension.parent == "custom://p/fn:fn-id"
    assert extension.key == "store://p/extension/security-report/bandit:e1"
    assert extension.spec.to_dict() == {"analyzer": "bandit"}
    assert extension.status.state == "CREATED"
    assert function.to_dict()["extensions"] == [_stored_extension()]


def test_add_extension_creates_it_on_the_parent(monkeypatch) -> None:
    client = _client(monkeypatch)
    function = _function()

    extension = function.add_extension("security-report", name="bandit", analyzer="bandit")

    assert client.post.call_args.args == ("/api/v1/-/p/functions/fn-id/extensions",)
    assert client.post.call_args.kwargs["payload"] == {
        "id": extension.id,
        "name": "bandit",
        "kind": "security-report",
        "project": "p",
        "parent": "custom://p/fn:fn-id",
        "spec": {"analyzer": "bandit"},
    }
    assert function.extensions == [extension]
    assert extension.parent == "custom://p/fn:fn-id"


def test_add_extension_names_it_after_its_kind_by_default(monkeypatch) -> None:
    client = _client(monkeypatch)

    _function().add_extension("autoscaler", auto_stop=3600)

    assert client.post.call_args.kwargs["payload"]["name"] == "autoscaler"


def test_a_project_adds_extensions_on_its_own_path(monkeypatch) -> None:
    client = _client(monkeypatch)
    project = entity_factory.build_entity_from_dict(
        {"name": "demo", "kind": "project", "metadata": {}, "spec": {}, "status": {}}
    )

    project.add_extension("project-compliance", name="compliance")

    assert client.post.call_args.args == ("/api/v1/projects/demo/extensions",)
    assert client.post.call_args.kwargs["payload"]["project"] == "demo"
    assert client.post.call_args.kwargs["payload"]["parent"] == "project://demo/demo:demo"


def test_delete_extension_deletes_it_by_id(monkeypatch) -> None:
    client = _client(monkeypatch)
    function = _function([_stored_extension("e1"), _stored_extension("e2", name="other")])

    function.delete_extension("e1")

    client.delete.assert_called_once_with("/api/v1/-/p/extensions/e1")
    assert [extension.id for extension in function.extensions] == ["e2"]


def _store(monkeypatch, upload: Mock) -> Mock:
    store = Mock()
    store.upload = upload
    store.get_file_info.return_value = [{"path": "report.sarif"}]
    monkeypatch.setattr(extension_processor_module, "get_default_store", Mock(return_value="s3://bucket"))
    monkeypatch.setattr(extension_processor_module, "get_store", Mock(return_value=store))
    return store


def test_upload_puts_the_files_in_the_extension_folder_and_records_them(monkeypatch) -> None:
    client = _client(monkeypatch)
    sent = []
    client.put.side_effect = lambda path, payload: sent.append(payload) or payload
    store = _store(monkeypatch, Mock(return_value=[f"{FOLDER}report.sarif"]))
    (extension,) = _function([_stored_extension()]).extensions

    extension.upload("out/report.sarif")

    store.upload.assert_called_once_with("out/report.sarif", FOLDER)
    assert client.put.call_args.args == ("/api/v1/-/p/extensions/e1",)
    uploading, ready = sent
    assert uploading["status"]["state"] == "UPLOADING"
    assert uploading["spec"] == {"analyzer": "bandit", "path": FOLDER}
    assert ready["status"] == {"state": "READY", "files": [{"path": "report.sarif"}]}
    assert extension.status.state == "READY"


def test_upload_keeps_the_path_of_the_spec(monkeypatch) -> None:
    _client(monkeypatch)
    store = _store(monkeypatch, Mock(return_value=[]))
    stored = _stored_extension()
    stored["spec"]["path"] = f"{FOLDER}reports/"
    (extension,) = _function([stored]).extensions

    extension.upload("out/report.sarif")

    store.upload.assert_called_once_with("out/report.sarif", f"{FOLDER}reports/")


def test_a_failed_upload_leaves_the_extension_in_error(monkeypatch) -> None:
    client = _client(monkeypatch)
    sent = []
    client.put.side_effect = lambda path, payload: sent.append(payload) or payload
    _store(monkeypatch, Mock(side_effect=OSError("disk full")))
    (extension,) = _function([_stored_extension()]).extensions

    with pytest.raises(EntityError, match="disk full"):
        extension.upload("out/report.sarif")

    assert [payload["status"]["state"] for payload in sent] == ["UPLOADING", "ERROR"]
    assert "disk full" in sent[-1]["status"]["message"]


def test_a_run_takes_its_extensions_in_the_same_form() -> None:
    run = entity_factory.build_entity_from_params(
        entity_type="run",
        project="p",
        kind="custom+run",
        task="custom+job://p/task-id",
        extensions=[{"kind": "autoscaler", "auto_stop": 3600}],
    )

    (extension,) = run.to_dict()["extensions"]
    assert extension == {
        "id": extension["id"],
        "kind": "autoscaler",
        "project": "p",
        "parent": f"custom+run://p/{run.name}:{run.id}",
        "spec": {"auto_stop": 3600},
    }


def test_a_function_takes_extensions_without_putting_them_in_its_spec() -> None:
    function = entity_factory.build_entity_from_params(
        entity_type="function",
        project="p",
        name="fn",
        kind="custom",
        extensions=[{"kind": "security-report", "name": "bandit", "analyzer": "bandit"}],
    )

    assert "extensions" not in function.spec.to_dict()
    (extension,) = function.to_dict()["extensions"]
    assert extension == {
        "id": extension["id"],
        "name": "bandit",
        "kind": "security-report",
        "project": "p",
        "parent": f"custom://p/fn:{function.id}",
        "spec": {"analyzer": "bandit"},
    }
