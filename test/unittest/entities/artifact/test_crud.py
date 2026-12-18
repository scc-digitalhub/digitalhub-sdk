# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities._mixin.material.utils as material_utils
import digitalhub.entities._processors.context.crud as crud_processor_module
import digitalhub.entities.artifact._base.crud as artifact_base_crud
import digitalhub.entities.artifact.artifact.crud as artifact_crud
import digitalhub.entities.artifact.crud as context_crud
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes, State
from digitalhub.entities._processors import crud_factory
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities.artifact._base.entity import Artifact
from digitalhub.factory.entity import entity_factory
from digitalhub.factory.registry import registry


def test_register_artifact_delegates_to_base_with_specific_kind(monkeypatch) -> None:
    source = "s3://my-bucket/models/my-model.pkl"
    register_base_artifact = Mock(return_value="artifact")
    monkeypatch.setattr(artifact_crud, "register_base_artifact", register_base_artifact)

    result = artifact_crud.register_artifact(
        project="my-project",
        source=source,
        name="my-model",
        description="Registered artifact",
        src_path="s3://my-bucket/incoming/my-model.pkl",
    )

    assert result == "artifact"
    register_base_artifact.assert_called_once_with(
        project="my-project",
        source=source,
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        name="my-model",
        uuid=None,
        version=None,
        description="Registered artifact",
        labels=None,
        embedded=False,
        extensions=None,
        src_path="s3://my-bucket/incoming/my-model.pkl",
    )


def test_register_base_artifact_uses_source_as_path_and_infers_name(monkeypatch) -> None:
    source = ["s3://my-bucket/models/my-model.pkl"]
    kind_warning = Mock()
    monkeypatch.setattr(crud_factory, "kind_warning", kind_warning)
    monkeypatch.setattr(material_utils, "name_warning", Mock())
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))

    artifact = artifact_base_crud.register_base_artifact(
        project="my-project",
        source=source,
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        uuid=None,
        version=None,
        description="Registered artifact",
        labels=None,
        embedded=False,
        extensions=None,
        src_path="s3://my-bucket/incoming/my-model.pkl",
        format=None,
    )

    kind_warning.assert_called_once_with(
        requested_kind=None,
        set_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        entity_type=EntityTypes.ARTIFACT.value,
    )
    assert isinstance(artifact, Artifact)
    assert artifact.name == "my-model"
    assert artifact.kind == EntityKinds.ARTIFACT_ARTIFACT.value
    assert artifact.metadata.description == "Registered artifact"
    assert artifact.spec.path == source[0]
    assert artifact.spec.src_path == "s3://my-bucket/incoming/my-model.pkl"
    assert artifact.status.state == State.READY.value


def _declare_schemes(monkeypatch, *schemes: str) -> None:
    builder = registry.get_entity_builder(EntityKinds.ARTIFACT_ARTIFACT.value)
    monkeypatch.setattr(type(builder), "ENTITY_SCHEMES", schemes)
    monkeypatch.setattr(crud_factory, "kind_warning", Mock())
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))


@pytest.mark.parametrize(
    ("name", "expected_name"),
    [
        ("llama3", "llama3"),
        (None, "llama3-latest"),
    ],
)
def test_register_keeps_a_source_whose_scheme_the_kind_declares(monkeypatch, name, expected_name) -> None:
    _declare_schemes(monkeypatch, "ollama")
    name_warning = Mock()
    monkeypatch.setattr(material_utils, "name_warning", name_warning)

    artifact = artifact_base_crud.register_base_artifact(
        project="my-project",
        source="ollama://llama3:latest",
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        name=name,
    )

    assert artifact.spec.path == "ollama://llama3:latest"
    assert artifact.name == expected_name
    assert name_warning.called is (name is None)


def test_register_rejects_a_scheme_the_kind_does_not_declare(monkeypatch) -> None:
    _declare_schemes(monkeypatch, "other")

    with pytest.raises(ValueError, match="Unknown scheme 'ollama'"):
        artifact_base_crud.register_base_artifact(
            project="my-project",
            source="ollama://llama3:latest",
            entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
            name="llama3",
        )


@pytest.mark.parametrize(
    ("source", "expected_name"),
    [
        ("sql://my-db/my-schema/my-table", "my-table"),
        ("postgresql://my-db/my-schema/my-table", "my-table"),
    ],
)
def test_build_register_name_uses_sql_table_name(monkeypatch, source, expected_name) -> None:
    name_warning = Mock()
    monkeypatch.setattr(material_utils, "name_warning", name_warning)

    assert (
        material_utils.build_register_name(
            name=None,
            source=source,
            entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        )
        == expected_name
    )
    name_warning.assert_called_once_with(
        inferred_name=expected_name,
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
    )


def test_build_log_name_from_source_rejects_invalid_sql_path() -> None:
    with pytest.raises(ValueError, match="Invalid SQL path"):
        material_utils.build_register_name(
            name=None,
            source="sql://my-db/my-schema/my-table/extra",
            entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        )


def test_register_rejects_multiple_sources() -> None:
    with pytest.raises(ValueError, match="register_artifact requires a single source path"):
        artifact_base_crud.register_base_artifact(
            project="my-project",
            source=["s3://bucket/one", "s3://bucket/two"],
            entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
            name="registered-artifact",
        )


def test_register_artifact_unwraps_single_source(monkeypatch) -> None:
    register_base_artifact = Mock(return_value="artifact")
    monkeypatch.setattr(artifact_crud, "register_base_artifact", register_base_artifact)

    result = artifact_crud.register_artifact(
        project="my-project",
        source=["sql://my-db/my-schema/my-table"],
        name="registered-table",
    )

    assert result == "artifact"
    register_base_artifact.assert_called_once_with(
        project="my-project",
        source=["sql://my-db/my-schema/my-table"],
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        name="registered-table",
        uuid=None,
        version=None,
        description=None,
        labels=None,
        embedded=False,
        extensions=None,
        src_path=None,
    )


def test_name_warning_logs_inferred_name(monkeypatch) -> None:
    logger = Mock()
    monkeypatch.setattr(material_utils, "logger", logger)

    material_utils.name_warning(
        inferred_name="my-model",
        entity_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
    )

    logger.warning.assert_called_once_with("Name not provided for 'artifact'. Inferred name: 'my-model'.")


def test_new_artifact_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Artifact)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = artifact_base_crud.new_artifact(
        project="my-project",
        name="artifact",
        kind="custom-artifact",
        uuid="artifact-id",
        version="1",
        description="An artifact",
        labels=["production"],
        embedded=True,
        path="s3://bucket/artifact.bin",
        extensions=[{"key": "value"}],
        format="bin",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="artifact",
        kind="custom-artifact",
        uuid="artifact-id",
        version="1",
        description="An artifact",
        labels=["production"],
        embedded=True,
        entity_type=EntityTypes.ARTIFACT.value,
        path="s3://bucket/artifact.bin",
        extensions=[{"key": "value"}],
        format="bin",
    )


def test_log_base_artifact_validates_source_creates_and_uploads(monkeypatch) -> None:
    eval_source = Mock()
    build_name = Mock(return_value="inferred-artifact")
    entity = Mock(spec=Artifact)
    create_entity = Mock(return_value=entity)
    upload = Mock()
    monkeypatch.setattr(crud_factory, "eval_local_source", eval_source)
    monkeypatch.setattr(crud_factory, "build_log_name_from_source", build_name)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "create_material_entity", create_entity)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "upload_material", upload)

    source = ["./artifact.bin"]
    result = artifact_base_crud.log_base_artifact(
        project="my-project",
        kind="custom-artifact",
        source=source,
        drop_existing=True,
        path="s3://bucket/artifact.bin",
        version="1",
        description="An artifact",
        labels=["production"],
        format="bin",
    )

    assert result is entity
    eval_source.assert_called_once_with(source)
    build_name.assert_called_once_with(source)
    create_entity.assert_called_once_with(
        Artifact,
        True,
        project="my-project",
        name="inferred-artifact",
        kind="custom-artifact",
        path="s3://bucket/artifact.bin",
        version="1",
        description="An artifact",
        labels=["production"],
        format="bin",
    )
    upload.assert_called_once_with(entity, source, False)


def test_log_artifact_warns_and_delegates_to_base(monkeypatch) -> None:
    kind_warning = Mock()
    log_base_artifact = Mock(return_value="artifact")
    monkeypatch.setattr(artifact_crud, "kind_warning", kind_warning)
    monkeypatch.setattr(artifact_crud, "log_base_artifact", log_base_artifact)

    result = artifact_crud.log_artifact(
        project="my-project",
        source="./artifact.bin",
        name="artifact",
        kind="wrong-kind",
        drop_existing=True,
        path="s3://bucket/artifact.bin",
        version="1",
        description="An artifact",
        labels=["production"],
        format="bin",
    )

    assert result == "artifact"
    kind_warning.assert_called_once_with(
        requested_kind="wrong-kind",
        set_kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        entity_type=EntityTypes.ARTIFACT.value,
    )
    log_base_artifact.assert_called_once_with(
        project="my-project",
        name="artifact",
        kind=EntityKinds.ARTIFACT_ARTIFACT.value,
        source="./artifact.bin",
        drop_existing=True,
        path="s3://bucket/artifact.bin",
        version="1",
        description="An artifact",
        labels=["production"],
        src_path=None,
        format="bin",
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_artifact",
            "read_context_entity",
            {"identifier": "artifact-key", "project": "my-project", "entity_id": "artifact-id"},
            {
                "identifier": "artifact-key",
                "entity_type": EntityTypes.ARTIFACT.value,
                "project": "my-project",
                "entity_id": "artifact-id",
            },
        ),
        (
            "get_artifact_versions",
            "read_context_entity_versions",
            {"identifier": "artifact", "project": "my-project"},
            {"identifier": "artifact", "entity_type": EntityTypes.ARTIFACT.value, "project": "my-project"},
        ),
        (
            "list_artifacts",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "artifact",
                "kind": "custom-artifact",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.ARTIFACT.value,
                "q": "query",
                "name": "artifact",
                "kind": "custom-artifact",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "import_artifact",
            "import_context_entity",
            {"file": "artifact.yaml", "key": "artifact-key", "reset_id": True, "context": "project"},
            None,
        ),
        ("load_artifact", "load_context_entity", {"file": "artifact.yaml", "context": "my-project"}, None),
        (
            "delete_artifact",
            "delete_context_entity",
            {
                "identifier": "artifact",
                "project": "my-project",
                "entity_id": "artifact-id",
                "delete_all_versions": True,
                "cascade": False,
            },
            {
                "identifier": "artifact",
                "entity_type": EntityTypes.ARTIFACT.value,
                "project": "my-project",
                "entity_id": "artifact-id",
                "delete_all_versions": True,
                "cascade": False,
            },
        ),
    ],
)
def test_artifact_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict | None,
    monkeypatch,
) -> None:
    entity = Mock(spec=Artifact)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(context_crud, function_name)(**kwargs)

    assert result == returned
    if function_name == "import_artifact":
        processor.assert_called_once_with(kwargs["file"], kwargs["key"], kwargs["reset_id"], kwargs["context"])
    elif function_name == "load_artifact":
        processor.assert_called_once_with(kwargs["file"], kwargs["context"])
    else:
        processor.assert_called_once_with(**expected_kwargs)


def test_update_artifact_updates_the_passed_entity(monkeypatch) -> None:
    # update_artifact(e) used to return a new object and leave e as it was,
    # unlike e.update() and update_project(p).
    obj = {
        "project": "my-project",
        "kind": "artifact",
        "name": "artifact",
        "id": "artifact-id",
        "metadata": {"project": "my-project", "name": "artifact", "version": "artifact-id"},
        "spec": {"path": "s3://bucket/artifact"},
        "status": {"state": "READY"},
    }
    entity = entity_factory.build_entity_from_dict(obj)
    payload = entity.to_dict()
    context = Mock()
    context.client.put.return_value = {**obj, "metadata": {**obj["metadata"], "description": "stored"}}
    monkeypatch.setattr(crud_processor_module, "resolve_client", Mock(return_value=context.client))

    assert context_crud.update_artifact(entity) is entity
    assert entity.metadata.description == "stored"
    assert context.client.put.call_args.kwargs["payload"] == {**payload, "extensions": None}


def test_register_artifact_creates_the_entity_ready(monkeypatch) -> None:
    create_entity = Mock(side_effect=lambda obj: obj)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", create_entity)

    artifact = artifact_crud.register_artifact(
        project="my-project",
        source="s3://my-bucket/models/my-model.pkl",
        name="my-model",
    )

    assert artifact.status.state == State.READY.value
    assert create_entity.call_args.args[-1].to_dict()["status"]["state"] == State.READY.value


def test_artifact_state_is_not_a_parameter(monkeypatch) -> None:
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))
    source = "s3://my-bucket/models/my-model.pkl"

    with pytest.raises(TypeError, match="state"):
        artifact_base_crud.new_artifact(
            project="my-project", name="my-model", kind=EntityKinds.ARTIFACT_ARTIFACT.value, path=source, state="READY"
        )
    with pytest.raises(TypeError, match="state"):
        artifact_crud.register_artifact(project="my-project", source=source, name="my-model", state="ERROR")


def test_update_leaves_the_stored_extensions_of_an_entity_read_from_a_list(monkeypatch) -> None:
    # Lists come back from Core with empty extensions: sending them would delete the stored ones.
    obj = {
        "project": "my-project",
        "kind": "artifact",
        "name": "artifact",
        "id": "artifact-id",
        "metadata": {"project": "my-project", "name": "artifact"},
        "spec": {"path": "s3://bucket/artifact"},
        "status": {"state": "READY"},
        "extensions": [],
    }
    entity = entity_factory.build_entity_from_dict(obj)
    client = Mock()
    client.put.return_value = obj
    monkeypatch.setattr(crud_processor_module, "resolve_client", Mock(return_value=client))

    entity.save(update=True)

    assert client.put.call_args.kwargs["payload"]["extensions"] is None
