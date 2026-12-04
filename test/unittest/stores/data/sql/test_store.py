# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from threading import RLock
from unittest.mock import MagicMock, Mock, call

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.schema import CreateSchema

from digitalhub.stores.data.sql import store as store_module
from digitalhub.stores.data.sql.store import MAX_SQL_CONNECTION_RETRIES, SqlStore
from digitalhub.utils.exceptions import ConfigError, StoreError


def _engine_args(schema: str) -> dict:
    return {
        "connect_args": {
            "timeout": store_module.ENGINE_CONNECTION_TIMEOUT,
            "startup_params": {"search_path": schema},
        },
        "pool_pre_ping": True,
    }


def test_get_engine_keeps_one_engine_per_schema(monkeypatch) -> None:
    store = object.__new__(SqlStore)
    store._engines = {}
    store._engine_lock = RLock()
    first_engine = Mock()
    second_engine = Mock()
    third_engine = Mock()
    create_engine = Mock(side_effect=[first_engine, second_engine, third_engine])
    monkeypatch.setattr(store_module, "create_engine", create_engine)

    assert store._get_engine("connection-one", "schema-one") is first_engine
    assert store._get_engine("connection-one", "schema-one") is first_engine
    assert store._get_engine("connection-one", "schema-two") is second_engine
    # New credentials: the engine is replaced and the old one closes its connections.
    assert store._get_engine("connection-two", "schema-one") is third_engine

    first_engine.dispose.assert_called_once_with()
    second_engine.dispose.assert_not_called()
    assert create_engine.call_args_list == [
        call("connection-one", **_engine_args("schema-one")),
        call("connection-one", **_engine_args("schema-two")),
        call("connection-two", **_engine_args("schema-one")),
    ]


def test_download_to_a_directory_writes_a_parquet_file_named_after_the_table(tmp_path) -> None:
    store = object.__new__(SqlStore)
    store._download_table = Mock(return_value="downloaded")

    assert store.download("sql://database/schema/items", tmp_path / "out") == "downloaded"

    store._download_table.assert_called_once_with(
        "schema",
        "items",
        str(tmp_path / "out" / "items.parquet"),
        database="database",
    )
    assert (tmp_path / "out").is_dir()


def test_check_factory_rejects_uri_database_mismatch() -> None:
    store = object.__new__(SqlStore)
    store._configurator = Mock()
    store._configurator.get_sql_conn_string.return_value = "connection-string"
    engine = Mock()
    engine.url.database = "configured"
    store._get_engine = Mock(return_value=engine)

    with pytest.raises(StoreError, match="requested.*configured"):
        store._check_factory(database="requested")

    engine.dispose.assert_not_called()
    engine.connect.assert_not_called()


def test_check_factory_accepts_matching_uri_database() -> None:
    store = object.__new__(SqlStore)
    store._configurator = Mock()
    store._configurator.get_sql_conn_string.return_value = "connection-string"
    engine = MagicMock()
    engine.url.database = "configured"
    store._get_engine = Mock(return_value=engine)

    assert store._check_factory(database="configured") is engine

    engine.connect.assert_called_once_with()


def _rejecting_engine() -> Mock:
    engine = Mock()
    engine.url.database = "database"
    engine.connect.side_effect = OperationalError("connect", {}, Exception("password authentication failed"))
    return engine


def test_check_factory_refreshes_rejected_credentials_and_retries(monkeypatch) -> None:
    # Since the engines were cached, the access was no longer checked: a
    # rejected password surfaced in the operation, and was never refreshed.
    store = object.__new__(SqlStore)
    store._engines = {}
    store._engine_lock = RLock()
    store._configurator = Mock()
    store._configurator.get_sql_conn_string.side_effect = ["old-credentials", "new-credentials"]
    store._configurator.eval_retry.return_value = True
    rejected = _rejecting_engine()
    accepted = MagicMock()
    accepted.url.database = "database"
    monkeypatch.setattr(store_module, "create_engine", Mock(side_effect=[rejected, accepted]))

    assert store._check_factory(schema="schema", database="database") is accepted

    store._configurator.eval_retry.assert_called_once_with()
    rejected.dispose.assert_called_once_with()
    assert store._engines == {"schema": ("new-credentials", accepted)}


def test_check_factory_retries_rejected_credentials_with_a_bounded_loop() -> None:
    store = object.__new__(SqlStore)
    store._configurator = Mock()
    store._configurator.get_sql_conn_string.return_value = "connection-string"
    store._configurator.eval_retry.return_value = True
    store._get_engine = Mock(return_value=_rejecting_engine())

    with pytest.raises(ConfigError, match="password authentication failed"):
        store._check_factory()

    assert store._get_engine.call_count == MAX_SQL_CONNECTION_RETRIES
    assert store._configurator.eval_retry.call_count == MAX_SQL_CONNECTION_RETRIES - 1


def test_check_factory_stops_when_credentials_cannot_be_refreshed() -> None:
    store = object.__new__(SqlStore)
    store._configurator = Mock()
    store._configurator.get_sql_conn_string.return_value = "connection-string"
    store._configurator.eval_retry.return_value = False
    store._get_engine = Mock(return_value=_rejecting_engine())

    with pytest.raises(ConfigError, match="No access to database"):
        store._check_factory()

    store._get_engine.assert_called_once()


def test_write_df_passes_uri_schema_and_database_to_factory(monkeypatch) -> None:
    store = object.__new__(SqlStore)
    dataframe = object()
    reader = Mock()
    engine = Mock()
    engine.url.database = "database"
    monkeypatch.setattr(store_module, "get_reader_by_object", Mock(return_value=reader))
    store._check_factory = Mock(return_value=engine)
    store._ensure_schema = Mock()

    assert store.write_df(dataframe, "postgresql://database/analytics/items") == "sql://database/analytics/items"

    store._check_factory.assert_called_once_with(schema="analytics", database="database")
    store._ensure_schema.assert_called_once_with(engine, "analytics")
    reader.write_table.assert_called_once_with(dataframe, "items", engine, "analytics")
    engine.dispose.assert_not_called()


def test_create_vector_table_passes_uri_database_to_factory() -> None:
    store = object.__new__(SqlStore)
    engine = MagicMock()
    store._check_factory = Mock(return_value=engine)
    store._ensure_schema = Mock()

    assert store.create_vector_table("postgresql://database/schema/items", "CREATE TABLE items") == ("schema", "items")

    store._check_factory.assert_called_once_with(schema="schema", database="database")
    store._ensure_schema.assert_called_once_with(engine, "schema")
    engine.dispose.assert_not_called()


def test_read_df_keeps_cached_engine_when_reader_fails(monkeypatch) -> None:
    store = object.__new__(SqlStore)
    engine = Mock()
    reader = Mock()
    reader.read_table.side_effect = RuntimeError("read failed")
    monkeypatch.setattr(store_module, "get_reader_by_engine", Mock(return_value=reader))
    store._check_factory = Mock(return_value=engine)
    monkeypatch.setattr(store_module, "Table", Mock(return_value=Mock()))
    monkeypatch.setattr(store_module, "select", Mock(return_value=Mock()))

    with pytest.raises(RuntimeError, match="read failed"):
        store.read_df("sql://database/public/items")

    store._check_factory.assert_called_once_with(schema="public", database="database")
    engine.dispose.assert_not_called()


def test_download_table_streams_batches_and_handles_null_first_batch(tmp_path) -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE items (id INTEGER NOT NULL, label TEXT)")
        connection.execute(
            text("INSERT INTO items (id, label) VALUES (:id, :label)"),
            [{"id": index, "label": None if index < 10_000 else "last"} for index in range(10_001)],
        )

    store = object.__new__(SqlStore)
    store._check_factory = Mock(return_value=engine)
    destination = str(tmp_path / "items.parquet")

    assert store._download_table("main", "items", destination) == destination

    table = pq.read_table(destination)
    assert table.num_rows == 10_001
    assert table.column("label").type == pa.string()
    assert table.column("label").to_pylist()[-1] == "last"


def test_download_table_writes_empty_parquet_table(tmp_path) -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE items (id INTEGER NOT NULL)")

    store = object.__new__(SqlStore)
    store._check_factory = Mock(return_value=engine)
    destination = str(tmp_path / "items.parquet")

    assert store._download_table("main", "items", destination) == destination
    assert pq.read_table(destination).num_rows == 0


@pytest.mark.parametrize(("exists", "created"), [(True, False), (False, True)])
def test_ensure_schema_creates_only_a_missing_schema(monkeypatch, exists, created) -> None:
    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    monkeypatch.setattr(store_module, "inspect", Mock(return_value=Mock(has_schema=Mock(return_value=exists))))

    SqlStore._ensure_schema(engine, "my-project")

    assert connection.execute.called is created
    if created:
        statement = connection.execute.call_args.args[0]
        assert isinstance(statement, CreateSchema)
        assert statement.element == "my-project"
        assert statement.if_not_exists is True


def test_database_is_read_from_the_credentials_without_connecting(monkeypatch) -> None:
    store = object.__new__(SqlStore)
    store._configurator = Mock()
    store._configurator.get_credentials.return_value = {"DB_DATABASE": "digitalhub"}
    store._check_factory = Mock()

    assert store.database == "digitalhub"
    store._configurator.get_credentials.assert_called_once_with(lowercase_keys=False)
    store._check_factory.assert_not_called()
