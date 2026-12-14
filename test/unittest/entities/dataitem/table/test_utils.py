# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities._mixin.material.utils as material_utils
import digitalhub.entities.dataitem.table.utils as table_utils
import digitalhub.stores.readers.data.api as reader_api
from digitalhub.entities.dataitem.table.models import TableSchema
from digitalhub.stores.data.sql.store import SqlStore


def test_read_data_sample_dispatches_source_list_by_first_path(monkeypatch) -> None:
    source = ["first.csv", "second.csv"]
    reader = Mock()
    reader.ROW_LIMIT_ARG = "n_rows"
    store = Mock()
    store.read_df.return_value = "dataframe"
    get_store = Mock(return_value=store)
    monkeypatch.setattr(reader_api, "get_reader_by_engine", Mock(return_value=reader))
    monkeypatch.setattr(table_utils, "get_store", get_store)

    result = table_utils.read_data_sample(source, file_format="csv", engine="polars", project="demo")

    assert result == "dataframe"
    get_store.assert_called_once_with("first.csv", "demo")
    store.read_df.assert_called_once_with(
        source,
        file_format="csv",
        engine="polars",
        n_rows=10,
    )


def test_process_data_kwargs_builds_path_from_explicit_default_store(monkeypatch) -> None:
    data = object()
    reader = Mock()
    reader.get_schema.return_value = {"fields": []}
    monkeypatch.setattr(reader_api, "get_reader_by_object", Mock(return_value=reader))
    monkeypatch.setattr(table_utils, "build_uuid", Mock(return_value="entity-id"))
    build_path = Mock(return_value="s3://bucket/project/dataitem/table/entity-id/table.parquet")
    monkeypatch.setattr(table_utils, "build_log_path_from_filename", build_path)

    result = table_utils.process_data_kwargs(
        "project",
        "table",
        data,
        default_store="s3://bucket",
        filename="table.parquet",
    )

    assert result == {
        "uuid": "entity-id",
        "path": "s3://bucket/project/dataitem/table/entity-id/table.parquet",
        "schema": {"fields": []},
    }
    build_path.assert_called_once_with(
        "project",
        "dataitem",
        "table",
        "entity-id",
        "table.parquet",
        default_store="s3://bucket",
    )


def test_process_data_kwargs_names_the_path_with_the_given_uuid(monkeypatch) -> None:
    reader = Mock()
    reader.get_schema.return_value = {"fields": []}
    monkeypatch.setattr(reader_api, "get_reader_by_object", Mock(return_value=reader))
    build_path = Mock(return_value="s3://bucket/project/dataitem/table/given-id/table.parquet")
    monkeypatch.setattr(table_utils, "build_log_path_from_filename", build_path)

    result = table_utils.process_data_kwargs(
        "project",
        "table",
        object(),
        default_store="s3://bucket",
        filename="table.parquet",
        uuid="given-id",
    )

    assert result["uuid"] == "given-id"
    assert build_path.call_args.args[3] == "given-id"


def test_process_data_kwargs_preserves_positional_path_argument(monkeypatch) -> None:
    data = object()
    reader = Mock()
    reader.get_schema.return_value = {"fields": []}
    monkeypatch.setattr(reader_api, "get_reader_by_object", Mock(return_value=reader))

    result = table_utils.process_data_kwargs(
        "project",
        "table",
        data,
        "s3://bucket/custom/path",
        ["input.csv"],
        None,
    )

    assert result == {"path": "s3://bucket/custom/path", "schema": {"fields": []}}


def _sql_store(monkeypatch) -> SqlStore:
    store = object.__new__(SqlStore)
    monkeypatch.setattr(SqlStore, "database", "digitalhub")
    monkeypatch.setattr(material_utils, "get_store", Mock(return_value=store))
    monkeypatch.setattr(table_utils, "get_store", Mock(return_value=store))
    return store


def test_process_data_kwargs_completes_a_table_of_the_project(monkeypatch) -> None:
    _sql_store(monkeypatch)
    reader = Mock()
    reader.get_schema.return_value = {"fields": []}
    monkeypatch.setattr(reader_api, "get_reader_by_object", Mock(return_value=reader))

    result = table_utils.process_data_kwargs("my-project", "sales", object(), "sql://sales", filename="sales.parquet")

    assert result["path"] == "sql://digitalhub/my-project/sales"


@pytest.mark.parametrize(
    ("path", "expected"),
    [(None, "sql://digitalhub/my-project/sales"), ("sql://orders", "sql://digitalhub/my-project/orders")],
)
def test_build_sql_table_path_completes_a_table_of_the_project(monkeypatch, path, expected) -> None:
    _sql_store(monkeypatch)

    assert table_utils.build_sql_table_path("my-project", "sales", path) == expected


@pytest.mark.parametrize("path", ["sql://digitalhub/analytics/sales", "s3://bucket/sales"])
def test_build_sql_table_path_accepts_only_a_table_name(monkeypatch, path) -> None:
    _sql_store(monkeypatch)

    with pytest.raises(ValueError, match=r"sql://<table>"):
        table_utils.build_sql_table_path("my-project", "sales", path)


def test_create_sql_table_creates_the_table_and_returns_its_schema(monkeypatch) -> None:
    store = _sql_store(monkeypatch)
    store.create_vector_table = Mock(return_value=("my-project", "sales"))
    store.get_schema_from_table = Mock(return_value={"fields": [{"name": "id", "type": "integer"}]})
    store.get_engine = Mock()

    schema = table_utils.create_sql_table(
        "my-project", "sql://digitalhub/my-project/sales", "CREATE TABLE sales (id int)"
    )

    assert schema == TableSchema.model_validate({"fields": [{"name": "id", "type": "integer"}]})
    store.create_vector_table.assert_called_once_with(
        "sql://digitalhub/my-project/sales", "CREATE TABLE sales (id int)"
    )
    store.get_schema_from_table.assert_called_once_with("sales", "my-project")
    store.get_engine.assert_not_called()
