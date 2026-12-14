# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._mixin.material.utils as material_utils
import digitalhub.entities.dataitem._base.crud as base_crud
import digitalhub.entities.dataitem.croissant.crud as croissant_crud
import digitalhub.entities.dataitem.crud as context_crud
import digitalhub.entities.dataitem.dataitem.crud as dataitem_crud
import digitalhub.entities.dataitem.table.crud as table_crud
import digitalhub.entities.dataitem.table.utils as table_utils
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes, State
from digitalhub.entities._processors import crud_factory
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.dataitem.croissant.entity import DataitemCroissant
from digitalhub.entities.dataitem.table.entity import DataitemTable
from digitalhub.entities.dataitem.table.models import TableSchema
from digitalhub.stores.data.sql.store import SqlStore


def test_register_dataitem_delegates_to_base_with_specific_kind(monkeypatch) -> None:
    register_base_dataitem = Mock(return_value="dataitem")
    monkeypatch.setattr(dataitem_crud, "register_base_dataitem", register_base_dataitem)

    result = dataitem_crud.register_dataitem(
        project="my-project",
        source="s3://my-bucket/data/data.csv",
        name="data",
    )

    assert result == "dataitem"
    register_base_dataitem.assert_called_once_with(
        project="my-project",
        source="s3://my-bucket/data/data.csv",
        entity_kind=EntityKinds.DATAITEM_DATAITEM.value,
        name="data",
        uuid=None,
        version=None,
        description=None,
        labels=None,
        embedded=False,
        extensions=None,
    )


def test_register_base_dataitem_passes_source_as_path(monkeypatch) -> None:
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))

    dataitem = base_crud.register_base_dataitem(
        project="my-project",
        source=["s3://my-bucket/data/data.csv"],
        entity_kind=EntityKinds.DATAITEM_DATAITEM.value,
        name="data",
        format=None,
    )

    assert dataitem.name == "data"
    assert dataitem.kind == EntityKinds.DATAITEM_DATAITEM.value
    assert dataitem.spec.path == "s3://my-bucket/data/data.csv"
    assert dataitem.status.state == State.READY.value


@pytest.mark.parametrize(
    ("crud_module", "register_name", "entity_kind", "entity_class"),
    [
        (table_crud, "register_table", EntityKinds.DATAITEM_TABLE.value, DataitemTable),
        (croissant_crud, "register_croissant", EntityKinds.DATAITEM_CROISSANT.value, DataitemCroissant),
    ],
)
def test_register_dataitem_specialized_delegates_to_base(
    crud_module, register_name, entity_kind, entity_class, monkeypatch
) -> None:
    dataitem = Mock(spec=entity_class)
    register_base_dataitem = Mock(return_value=dataitem)
    monkeypatch.setattr(crud_module, "register_base_dataitem", register_base_dataitem)

    result = getattr(crud_module, register_name)(
        project="my-project",
        source="s3://my-bucket/data/data.csv",
        name="data",
    )

    assert result is dataitem
    expected_kwargs = {
        "project": "my-project",
        "source": "s3://my-bucket/data/data.csv",
        "entity_kind": entity_kind,
        "name": "data",
        "uuid": None,
        "version": None,
        "description": None,
        "labels": None,
        "embedded": False,
        "extensions": None,
    }
    if register_name == "register_table":
        expected_kwargs["schema"] = None
    register_base_dataitem.assert_called_once_with(**expected_kwargs)


def test_new_dataitem_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Dataitem)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = base_crud.new_dataitem(
        project="my-project",
        name="data",
        kind="custom-dataitem",
        uuid="data-id",
        version="1",
        description="A dataitem",
        labels=["raw"],
        embedded=True,
        path="s3://bucket/data.csv",
        extensions=[{"key": "value"}],
        format="csv",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="data",
        kind="custom-dataitem",
        uuid="data-id",
        version="1",
        description="A dataitem",
        labels=["raw"],
        embedded=True,
        entity_type=EntityTypes.DATAITEM.value,
        path="s3://bucket/data.csv",
        extensions=[{"key": "value"}],
        format="csv",
    )


def test_log_base_dataitem_validates_source_creates_and_uploads(monkeypatch) -> None:
    eval_source = Mock()
    build_name = Mock(return_value="inferred-data")
    entity = Mock(spec=Dataitem)
    create_entity = Mock(return_value=entity)
    upload = Mock()
    monkeypatch.setattr(crud_factory, "eval_local_source", eval_source)
    monkeypatch.setattr(crud_factory, "build_log_name_from_source", build_name)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "create_material_entity", create_entity)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "upload_material", upload)

    source = ["./data.csv"]
    result = base_crud.log_base_dataitem(
        project="my-project",
        kind="custom-dataitem",
        source=source,
        drop_existing=True,
        path="s3://bucket/data.csv",
        version="1",
        description="A dataitem",
        labels=["raw"],
        format="csv",
    )

    assert result is entity
    eval_source.assert_called_once_with(source)
    build_name.assert_called_once_with(source)
    create_entity.assert_called_once_with(
        Dataitem,
        True,
        project="my-project",
        name="inferred-data",
        kind="custom-dataitem",
        path="s3://bucket/data.csv",
        version="1",
        description="A dataitem",
        labels=["raw"],
        format="csv",
    )
    upload.assert_called_once_with(entity, source, False)


def test_log_dataitem_warns_and_delegates_to_base(monkeypatch) -> None:
    kind_warning = Mock()
    log_base_dataitem = Mock(return_value="dataitem")
    monkeypatch.setattr(dataitem_crud, "kind_warning", kind_warning)
    monkeypatch.setattr(dataitem_crud, "log_base_dataitem", log_base_dataitem)

    result = dataitem_crud.log_dataitem(
        project="my-project",
        source="./data.csv",
        name="data",
        kind="wrong-kind",
    )

    assert result == "dataitem"
    kind_warning.assert_called_once_with(
        requested_kind="wrong-kind",
        set_kind=EntityKinds.DATAITEM_DATAITEM.value,
        entity_type=EntityTypes.DATAITEM.value,
    )
    log_base_dataitem.assert_called_once_with(
        project="my-project",
        name="data",
        kind=EntityKinds.DATAITEM_DATAITEM.value,
        source="./data.csv",
        drop_existing=False,
        path=None,
        version=None,
        description=None,
        labels=None,
    )


@pytest.mark.parametrize(
    ("source", "data", "sql"),
    [
        (None, None, None),
        ("data.csv", object(), None),
        ("data.csv", None, "select * from data"),
        (None, object(), "select * from data"),
    ],
)
def test_log_table_rejects_zero_or_multiple_sources(source, data, sql) -> None:
    with pytest.raises(ValueError, match="Either source, data, or sql must be provided"):
        table_crud.log_table("my-project", source=source, data=data, sql=sql, name="data")


@pytest.mark.parametrize(
    ("data", "sql", "message"),
    [
        (object(), None, "from a dataframe"),
        (None, "select * from data", "from SQL"),
    ],
)
def test_log_table_requires_a_name_for_data_and_sql(data, sql, message) -> None:
    with pytest.raises(ValueError, match=f"A name is required when logging a table {message}"):
        table_crud.log_table("my-project", data=data, sql=sql)


def _sql_store(monkeypatch) -> SqlStore:
    store = object.__new__(SqlStore)
    monkeypatch.setattr(SqlStore, "database", "digitalhub")
    monkeypatch.setattr(material_utils, "get_store", Mock(return_value=store))
    monkeypatch.setattr(table_utils, "get_store", Mock(return_value=store))
    store.create_vector_table = Mock(return_value=("my-project", "sales"))
    store.get_schema_from_table = Mock(return_value={"fields": [{"name": "id", "type": "integer"}]})
    return store


def test_log_table_from_sql_creates_a_ready_table_with_the_schema_of_the_new_table(monkeypatch) -> None:
    store = _sql_store(monkeypatch)
    create_entity = Mock(side_effect=lambda obj: obj)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", create_entity)

    table = table_crud.log_table("my-project", sql="CREATE TABLE sales (id int)", name="sales")

    store.create_vector_table.assert_called_once_with(
        "sql://digitalhub/my-project/sales", "CREATE TABLE sales (id int)"
    )
    create_entity.assert_called_once_with(table)
    assert table.kind == EntityKinds.DATAITEM_TABLE.value
    assert table.spec.path == "sql://digitalhub/my-project/sales"
    assert table.spec.schema_ == TableSchema.model_validate({"fields": [{"name": "id", "type": "integer"}]})
    assert table.status.state == State.READY.value


def test_log_table_from_sql_checks_the_parameters_before_creating_the_table(monkeypatch) -> None:
    store = _sql_store(monkeypatch)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))

    with pytest.raises(TypeError, match="unknown"):
        table_crud.log_table("my-project", sql="CREATE TABLE sales (id int)", name="sales", unknown=1)
    store.create_vector_table.assert_not_called()


def test_log_table_from_sql_drops_the_existing_versions_after_creating_the_table(monkeypatch) -> None:
    store = _sql_store(monkeypatch)
    calls = Mock()
    store.create_vector_table = calls.create_table
    store.create_vector_table.return_value = ("my-project", "sales")
    monkeypatch.setattr(ContextEntityCRUDProcessor, "delete_context_entity", calls.delete_entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", calls.create_entity)

    table_crud.log_table("my-project", sql="CREATE TABLE sales (id int)", name="sales", drop_existing=True)

    assert [call[0] for call in calls.mock_calls] == ["create_table", "delete_entity", "create_entity"]
    calls.delete_entity.assert_called_once_with(
        "sales", project="my-project", entity_type=EntityTypes.DATAITEM.value, delete_all_versions=True
    )


@pytest.mark.parametrize(
    ("crud_module", "log_name", "kind"),
    [
        (table_crud, "log_table", EntityKinds.DATAITEM_TABLE.value),
        (croissant_crud, "log_croissant", EntityKinds.DATAITEM_CROISSANT.value),
    ],
)
def test_log_dataitem_specialized_delegates_to_implementation(crud_module, log_name, kind, monkeypatch) -> None:
    if log_name == "log_croissant":
        implementation = Mock(return_value="dataitem")
        dataitem = Mock(spec=DataitemCroissant)
        dataitem.metadata = SimpleNamespace(name=None, description=None, labels=None)
        implementation.return_value = dataitem
        build_kwargs = Mock(return_value={})
        monkeypatch.setattr(crud_module, "log_base_dataitem", implementation)
        monkeypatch.setattr(crud_module, "validate_croissant_source", Mock(return_value="metadata.json"))
        monkeypatch.setattr(crud_module, "build_croissant_kwargs", build_kwargs)
        monkeypatch.setattr(crud_module, "get_croissant_dataset", Mock(return_value=object()))
        monkeypatch.setattr(crud_module, "get_files_from_croissant", Mock(return_value=[]))
        monkeypatch.setattr(crud_module, "get_metadata_fields_from_croissant", Mock(return_value=(None, None, None)))
        result = getattr(crud_module, log_name)(project="my-project", name="data", source="metadata.json")
        assert result is dataitem
        implementation.assert_called_once()
        assert implementation.call_args.kwargs["kind"] == kind
        assert build_kwargs.call_args.args == ()
        assert build_kwargs.call_args.kwargs["project"] == "my-project"
        assert build_kwargs.call_args.kwargs["entity_type"] == EntityTypes.DATAITEM.value
        assert build_kwargs.call_args.kwargs["name"] == "data"
        assert build_kwargs.call_args.kwargs["path"] is None
        assert callable(build_kwargs.call_args.kwargs["default_store"])
        dataitem.update.assert_called_once_with()
        return

    entity = Mock(spec=Dataitem)
    create_entity = Mock(return_value=entity)
    upload = Mock()
    monkeypatch.setattr(ContextEntityMaterialProcessor, "create_material_entity", create_entity)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "upload_material", upload)
    monkeypatch.setattr(crud_module, "read_data_sample", Mock(return_value=object()))
    monkeypatch.setattr(crud_module, "process_data_kwargs", Mock(return_value={}))
    monkeypatch.setattr(crud_module, "post_process", Mock(return_value="dataitem"))

    result = getattr(crud_module, log_name)(project="my-project", source="data.csv", name="data")

    assert result == "dataitem"
    create_entity.assert_called_once_with(
        DataitemTable,
        False,
        project="my-project",
        name="data",
        kind=kind,
        description=None,
        labels=None,
    )
    upload.assert_called_once_with(entity, "data.csv", False)


def test_update_dataitem_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert context_crud.update_dataitem(entity) is entity
    update_entity.assert_called_once_with(entity)


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_dataitem",
            "read_context_entity",
            {"identifier": "data-key", "project": "my-project", "entity_id": "data-id"},
            {
                "identifier": "data-key",
                "entity_type": EntityTypes.DATAITEM.value,
                "project": "my-project",
                "entity_id": "data-id",
            },
        ),
        (
            "get_dataitem_versions",
            "read_context_entity_versions",
            {"identifier": "data", "project": "my-project"},
            {"identifier": "data", "entity_type": EntityTypes.DATAITEM.value, "project": "my-project"},
        ),
        (
            "list_dataitems",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "data",
                "kind": "table",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.DATAITEM.value,
                "q": "query",
                "name": "data",
                "kind": "table",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "import_dataitem",
            "import_context_entity",
            {"file": "data.yaml", "key": "data-key", "reset_id": True, "context": "project"},
            {"file": "data.yaml", "key": "data-key", "reset_id": True, "context": "project"},
        ),
        (
            "load_dataitem",
            "load_context_entity",
            {"file": "data.yaml", "context": "my-project"},
            {"file": "data.yaml", "context": "my-project"},
        ),
    ],
)
def test_dataitem_read_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict,
    monkeypatch,
) -> None:
    entity = Mock(spec=Dataitem)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(context_crud, function_name)(**kwargs)

    assert result == returned
    if function_name == "import_dataitem":
        processor.assert_called_once_with(
            expected_kwargs["file"],
            expected_kwargs["key"],
            expected_kwargs["reset_id"],
            expected_kwargs["context"],
        )
    elif function_name == "load_dataitem":
        processor.assert_called_once_with(expected_kwargs["file"], expected_kwargs["context"])
    else:
        processor.assert_called_once_with(**expected_kwargs)


def test_register_table_completes_a_table_of_the_project(monkeypatch) -> None:
    monkeypatch.setattr(material_utils, "get_store", Mock(return_value=object.__new__(SqlStore)))
    monkeypatch.setattr(SqlStore, "database", "digitalhub")
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity", Mock(side_effect=lambda obj: obj))

    table = table_crud.register_table(project="my-project", source=["sql://sales"])

    assert table.name == "sales"
    assert table.spec.path == "sql://digitalhub/my-project/sales"
    assert table.status.state == State.READY.value
