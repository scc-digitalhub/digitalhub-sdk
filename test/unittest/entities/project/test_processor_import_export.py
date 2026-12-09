# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import digitalhub.entities.project._base.processor as processor_module
from digitalhub.entities._processors.context.executable import ContextEntityExecutableProcessor
from digitalhub.entities.function._base.entity import Function
from digitalhub.entities.project._base.processor import ProjectProcessor


def _processor_with_reordered_sections(monkeypatch) -> ProjectProcessor:
    monkeypatch.setattr(processor_module, "SECTIONS", {"functions": "function", "artifacts": "artifact"})
    processor = ProjectProcessor(Mock())
    processor._is_embedded = Mock(return_value=False)
    return processor


def _project_entities() -> dict:
    return {
        "spec": {
            "functions": [{"metadata": {"ref": "local://function.yaml"}}],
            "artifacts": [{"metadata": {"ref": "local://artifact.yaml"}}],
        }
    }


def test_import_entities_selects_processor_independently_of_entity_type_order(monkeypatch) -> None:
    processor = _processor_with_reordered_sections(monkeypatch)
    monkeypatch.setattr(processor_module, "has_local_scheme", Mock(return_value=True))
    executable_import = Mock()
    monkeypatch.setattr(ContextEntityExecutableProcessor, "import_executable_entity", executable_import)

    processor._import_entities("project", _project_entities(), reset_id=True)

    processor.crud_processor.import_context_entity.assert_called_once_with(
        file="local://artifact.yaml", reset_id=True, context="project"
    )
    executable_import.assert_called_once_with(Function, file="local://function.yaml", reset_id=True, context="project")


def test_import_embedded_entities_creates_them_with_singular_entity_types(monkeypatch) -> None:
    processor = ProjectProcessor(Mock())
    processor._is_embedded = Mock(return_value=True)
    entities = {
        "artifacts": [{"metadata": {}}],
        "dataitems": [{"metadata": {}}],
        "models": [{"metadata": {}}],
        "functions": [{"metadata": {}}],
        "workflows": [{"metadata": {}}],
    }
    built = Mock()
    build_entity = Mock(return_value=built)
    monkeypatch.setattr(processor_module.entity_factory, "build_entity_from_dict", build_entity)

    processor._import_entities("project", {"spec": entities})

    assert [call.kwargs["entity_type"] for call in build_entity.call_args_list] == [
        "artifact",
        "dataitem",
        "model",
        "function",
        "workflow",
    ]
    assert processor.crud_processor.create_context_entity.call_count == 5
    processor.crud_processor.create_context_entity.assert_called_with(built)
    built.save.assert_not_called()


def test_load_entities_selects_processor_independently_of_entity_type_order(monkeypatch) -> None:
    processor = _processor_with_reordered_sections(monkeypatch)
    monkeypatch.setattr(processor_module, "has_local_scheme", Mock(return_value=True))
    executable_load = Mock()
    monkeypatch.setattr(ContextEntityExecutableProcessor, "load_executable_entity", executable_load)

    processor._load_entities(_project_entities())

    processor.crud_processor.load_context_entity.assert_called_once_with("local://artifact.yaml")
    executable_load.assert_called_once_with(Function, "local://function.yaml")


def _project(tmp_path, obj: dict) -> SimpleNamespace:
    return SimpleNamespace(
        name="project",
        ENTITY_TYPE="project",
        spec=SimpleNamespace(source=str(tmp_path)),
        to_dict=Mock(return_value=obj),
    )


def _entity(embedded: bool, obj: dict) -> SimpleNamespace:
    return SimpleNamespace(
        metadata=SimpleNamespace(embedded=embedded),
        to_dict=Mock(return_value=obj),
        export=Mock(return_value="artifact.yaml"),
    )


def test_export_lists_every_section_and_writes_references_for_non_embedded_entities(monkeypatch, tmp_path) -> None:
    processor = ProjectProcessor(Mock())
    processor.read_project_entity = Mock()
    artifact = _entity(
        False,
        {
            "key": "artifact-key",
            "metadata": {"project": "project", "name": "a", "version": "v1", "embedded": False},
            "spec": {"path": "a.bin"},
            "status": {},
        },
    )
    processor.crud_processor.list_context_entities.side_effect = lambda project, entity_type: (
        [artifact] if entity_type == "artifact" else []
    )
    project = _project(tmp_path, {"spec": {"source": str(tmp_path)}})
    write_yaml = Mock()
    monkeypatch.setattr(processor_module, "write_yaml", write_yaml)

    result = processor.export_project_entity(project)

    expected_path = tmp_path / "projects-project.yaml"
    assert result == str(expected_path)
    assert [call.args for call in processor.crud_processor.list_context_entities.call_args_list] == [
        ("project", entity_type) for entity_type in processor_module.SECTIONS.values()
    ]
    processor.read_project_entity.assert_not_called()
    processor.crud_processor.read_context_entity.assert_not_called()
    artifact.export.assert_called_once_with()
    write_yaml.assert_called_once_with(
        expected_path,
        {
            "spec": {
                "source": str(tmp_path),
                "artifacts": [
                    {"key": "artifact-key", "metadata": {"project": "project", "name": "a", "ref": "artifact.yaml"}}
                ],
                "dataitems": [],
                "models": [],
                "functions": [],
                "workflows": [],
            }
        },
    )


def test_export_writes_embedded_entities_whole(monkeypatch, tmp_path) -> None:
    processor = ProjectProcessor(Mock())
    entity = {"key": "artifact-key", "metadata": {"embedded": True}, "spec": {"path": "artifact.bin"}}
    artifact = _entity(True, entity)
    processor.crud_processor.list_context_entities.side_effect = lambda project, entity_type: (
        [artifact] if entity_type == "artifact" else []
    )
    project = _project(tmp_path, {"spec": {}})
    write_yaml = Mock()
    monkeypatch.setattr(processor_module, "write_yaml", write_yaml)

    processor.export_project_entity(project)

    artifact.export.assert_not_called()
    assert write_yaml.call_args.args[1]["spec"]["artifacts"] == [entity]


def _project_file() -> dict:
    return {
        "name": "demo",
        "kind": "project",
        "spec": {"source": "./", "artifacts": [{"metadata": {"ref": "local://artifact.yaml"}}]},
    }


def test_import_creates_the_project_without_its_entities_and_imports_them_from_the_file(monkeypatch) -> None:
    obj = _project_file()
    monkeypatch.setattr(processor_module, "read_yaml", Mock(return_value=obj))
    processor = ProjectProcessor(Mock())
    processor.create_project_entity = Mock()
    processor.read_project_entity = Mock()
    processor._import_entities = Mock()

    project = processor.import_project_entity("project.yaml")

    assert project.spec.artifacts == []
    processor.create_project_entity.assert_called_once_with(project)
    processor._import_entities.assert_called_once_with("demo", obj, reset_id=False)
    processor.read_project_entity.assert_not_called()


def test_load_updates_the_project_without_its_entities_and_loads_them_from_the_file(monkeypatch) -> None:
    obj = _project_file()
    monkeypatch.setattr(processor_module, "read_yaml", Mock(return_value=obj))
    processor = ProjectProcessor(Mock())
    processor.update_project_entity = Mock()
    processor.read_project_entity = Mock()
    processor._load_entities = Mock()

    project = processor.load_project_entity("project.yaml")

    assert project.spec.artifacts == []
    processor.update_project_entity.assert_called_once_with(project)
    processor._load_entities.assert_called_once_with(obj)
    processor.read_project_entity.assert_not_called()
