# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.model._base.crud as base_crud
import digitalhub.entities.model.crud as context_crud
import digitalhub.entities.model.model.crud as model_crud
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes, State
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities.model._base.entity import Model

MODEL_SPEC_FIELDS = {
    "framework",
    "algorithm",
    "parameters",
    "flavor",
    "model_config",
    "input_datasets",
    "signature",
    "base_model",
    "model_id",
    "model_revision",
    "entry",
    "inputs",
    "outputs",
    "source_format",
    "keep_params_in_input",
    "sanitize_input_names",
    "target",
    "opt_level",
    "manifest",
    "opset",
}


def assert_base_model_call_without_none_spec(mock: Mock, expected: dict) -> None:
    actual = {
        key: value for key, value in mock.call_args.kwargs.items() if key not in MODEL_SPEC_FIELDS or value is not None
    }
    assert actual == expected


def test_register_model_delegates_to_base_with_specific_kind(monkeypatch) -> None:
    register_base_model = Mock(return_value="model")
    monkeypatch.setattr(model_crud, "register_base_model", register_base_model)

    result = model_crud.register_model(
        project="my-project",
        source="s3://my-bucket/models/model.bin",
        name="model",
    )

    assert result == "model"
    assert_base_model_call_without_none_spec(
        register_base_model,
        {
            "project": "my-project",
            "source": "s3://my-bucket/models/model.bin",
            "entity_kind": EntityKinds.MODEL_MODEL.value,
            "name": "model",
            "uuid": None,
            "version": None,
            "description": None,
            "labels": None,
            "embedded": False,
            "extensions": None,
        },
    )


def test_register_base_model_passes_source_as_path(monkeypatch) -> None:
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))

    model = base_crud.register_base_model(
        project="my-project",
        source=["s3://my-bucket/models/model.bin"],
        entity_kind=EntityKinds.MODEL_MODEL.value,
        name="model",
        framework=None,
        algorithm="resnet",
    )

    assert model.name == "model"
    assert model.kind == EntityKinds.MODEL_MODEL.value
    assert model.spec.path == "s3://my-bucket/models/model.bin"
    assert model.spec.algorithm == "resnet"
    assert model.status.state == State.READY.value


def test_new_model_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Model)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = base_crud.new_model(
        project="my-project",
        name="model",
        kind="custom-model",
        uuid="model-id",
        version="1",
        description="A model",
        labels=["production"],
        embedded=True,
        path="s3://bucket/model.bin",
        extensions=[{"key": "value"}],
        framework="custom",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="model",
        kind="custom-model",
        uuid="model-id",
        version="1",
        description="A model",
        labels=["production"],
        embedded=True,
        entity_type=EntityTypes.MODEL.value,
        path="s3://bucket/model.bin",
        extensions=[{"key": "value"}],
        framework="custom",
    )


def test_log_base_model_builds_payload_for_local_source(monkeypatch, tmp_path) -> None:
    source = tmp_path / "model.bin"
    source.write_bytes(b"model")
    model = Mock(spec=Model)
    create_entity = Mock(return_value=model)
    upload = Mock()
    monkeypatch.setattr(ContextEntityMaterialProcessor, "create_material_entity", create_entity)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "upload_material", upload)

    result = base_crud.log_base_model(
        project="my-project",
        kind="custom-model",
        source=str(source),
        path="s3://bucket/model.bin",
        format="bin",
        framework=None,
        algorithm="resnet",
    )

    assert result is model
    create_entity.assert_called_once_with(
        Model,
        False,
        project="my-project",
        name="model",
        kind="custom-model",
        path="s3://bucket/model.bin",
        version=None,
        description=None,
        labels=None,
        algorithm="resnet",
        format="bin",
    )
    upload.assert_called_once_with(model, str(source), False)


@pytest.mark.parametrize(
    ("crud_module", "log_name", "kind"),
    [
        (model_crud, "log_model", EntityKinds.MODEL_MODEL.value),
    ],
)
def test_log_model_specialized_delegates_to_base(crud_module, log_name, kind, monkeypatch) -> None:
    log_base_model = Mock(return_value="model")
    monkeypatch.setattr(crud_module, "log_base_model", log_base_model)

    result = getattr(crud_module, log_name)(
        project="my-project",
        source="./model.bin",
        name="model",
        drop_existing=True,
        path="s3://bucket/model.bin",
        version="1",
        description="A model",
        labels=["production"],
        format="bin",
    )

    assert result == "model"
    assert_base_model_call_without_none_spec(
        log_base_model,
        {
            "project": "my-project",
            "name": "model",
            "kind": kind,
            "source": "./model.bin",
            "drop_existing": True,
            "path": "s3://bucket/model.bin",
            "version": "1",
            "description": "A model",
            "labels": ["production"],
            "format": "bin",
        },
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_model",
            "read_context_entity",
            {"identifier": "model-key", "project": "my-project", "entity_id": "model-id"},
            {
                "identifier": "model-key",
                "entity_type": EntityTypes.MODEL.value,
                "project": "my-project",
                "entity_id": "model-id",
            },
        ),
        (
            "get_model_versions",
            "read_context_entity_versions",
            {"identifier": "model", "project": "my-project"},
            {"identifier": "model", "entity_type": EntityTypes.MODEL.value, "project": "my-project"},
        ),
        (
            "list_models",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "model",
                "kind": "custom-model",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.MODEL.value,
                "q": "query",
                "name": "model",
                "kind": "custom-model",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "import_model",
            "import_context_entity",
            {"file": "model.yaml", "key": "model-key", "reset_id": True, "context": "project"},
            {"file": "model.yaml", "key": "model-key", "reset_id": True, "context": "project"},
        ),
        (
            "load_model",
            "load_context_entity",
            {"file": "model.yaml", "context": "my-project"},
            {"file": "model.yaml", "context": "my-project"},
        ),
    ],
)
def test_model_read_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Model)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(context_crud, function_name)(**kwargs)

    assert result == returned
    if function_name == "import_model":
        processor.assert_called_once_with(
            expected_kwargs["file"],
            expected_kwargs["key"],
            expected_kwargs["reset_id"],
            expected_kwargs["context"],
        )
    elif function_name == "load_model":
        processor.assert_called_once_with(expected_kwargs["file"], expected_kwargs["context"])
    else:
        processor.assert_called_once_with(**expected_kwargs)


def test_update_model_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert context_crud.update_model(entity) is entity
    update_entity.assert_called_once_with(entity)
