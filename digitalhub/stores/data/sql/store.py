# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from threading import RLock
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy import MetaData, Table, create_engine, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.schema import CreateSchema

from digitalhub.stores.client.common.enums import ConfigurationVars
from digitalhub.stores.data._base.credentials import StoreCredentials
from digitalhub.stores.data._base.store import Store
from digitalhub.stores.data.sql.configurator import SqlStoreConfigurator
from digitalhub.stores.data.sql.utils import get_schema_from_columns
from digitalhub.stores.readers.data.api import get_reader_by_engine, get_reader_by_object
from digitalhub.utils.exceptions import ConfigError, StoreError
from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.types import Dataframe, SourcesOrListOfSources
from digitalhub.utils.uri_utils import parse_sql_path

logger = get_logger(__name__)

ENGINE_CONNECTION_TIMEOUT = 30
MAX_SQL_CONNECTION_RETRIES = 3
_BATCH_SIZE = 10_000


def _arrow_type_from_sqlalchemy(column_type: Any) -> pa.DataType | None:
    """Map common SQL scalar types to stable Arrow types across batches."""
    try:
        python_type = column_type.python_type
    except (AttributeError, NotImplementedError):
        return None

    if python_type is bool:
        return pa.bool_()
    if issubclass(python_type, int):
        return pa.int64()
    if issubclass(python_type, float):
        return pa.float64()
    if issubclass(python_type, str):
        return pa.string()
    if issubclass(python_type, bytes):
        return pa.binary()
    if issubclass(python_type, datetime):
        timezone = "UTC" if getattr(column_type, "timezone", False) else None
        return pa.timestamp("us", tz=timezone)
    if issubclass(python_type, date):
        return pa.date32()
    if issubclass(python_type, time):
        return pa.time64("us")
    if issubclass(python_type, Decimal):
        precision = getattr(column_type, "precision", None)
        scale = getattr(column_type, "scale", None) or 0
        if precision is not None:
            if precision <= 38:
                return pa.decimal128(precision, scale)
            return pa.decimal256(precision, scale)
    return None


class SqlStore(Store):
    """
    Store that reads and writes tables in a SQL database.
    """

    def __init__(self, credentials: StoreCredentials) -> None:
        self._configurator: SqlStoreConfigurator = SqlStoreConfigurator(credentials)
        # One engine per schema, with the connection string it was built from.
        self._engines: dict[str | None, tuple[str, Engine]] = {}
        self._engine_lock = RLock()

    @property
    def database(self) -> str:
        """Database of the configured credentials, read without connecting."""
        return self._configurator.get_credentials(lowercase_keys=False)[ConfigurationVars.DB_DATABASE.value]

    ##############################
    # I/O methods
    ##############################

    def download(
        self,
        src: str,
        dst: Path,
        overwrite: bool = False,
    ) -> str:
        """
        Download a SQL table as a Parquet file to local storage.
        """
        parsed = parse_sql_path(src)
        self._check_local_dst(str(dst))
        if dst.suffix == "":
            dst = dst / (parsed["table"] + ".parquet")
        elif dst.suffix != ".parquet":
            raise StoreError("The destination path must be a directory or a parquet file.")

        self._check_overwrite(dst, overwrite)
        dst.parent.mkdir(parents=True, exist_ok=True)
        return self._download_table(parsed["schema"], parsed["table"], str(dst), database=parsed["database"])

    def get_file_info(
        self,
        root: str,
        paths: list[tuple[str, str]],
    ) -> list[dict]:
        """
        File metadata is not tracked for SQL tables.
        """
        return []

    ##############################
    # Datastore methods
    ##############################

    def read_df(
        self,
        path: SourcesOrListOfSources,
        file_format: str | None = None,
        engine: str | None = None,
        **kwargs,
    ) -> Dataframe:
        """
        Read a DataFrame from a SQL table.
        """
        if isinstance(path, list):
            raise StoreError("SQL store can only read a single DataFrame at a time.")

        reader = get_reader_by_engine(engine)
        parsed = parse_sql_path(path)
        schema = parsed["schema"]
        table = parsed["table"]
        sql_engine = self._check_factory(schema=schema, database=parsed["database"])

        sa_table = Table(table, MetaData(), autoload_with=sql_engine)
        stm = select(sa_table)
        return reader.read_table(stm, sql_engine, **kwargs)

    def write_df(
        self,
        df: Any,
        dst: str,
        extension: str | None = None,
        **kwargs,
    ) -> str:
        """
        Write a DataFrame to a SQL database table.
        """
        parsed = parse_sql_path(dst)
        reader = get_reader_by_object(df)
        engine = self._check_factory(schema=parsed["schema"], database=parsed["database"])
        self._ensure_schema(engine, parsed["schema"])
        reader.write_table(df, parsed["table"], engine, parsed["schema"], **kwargs)
        return f"sql://{engine.url.database}/{parsed['schema']}/{parsed['table']}"

    ##############################
    # Utils methods
    ##############################

    def create_vector_table(self, path: str, sql: str) -> tuple[str, str]:
        """
        Create a SQL table with vector extension.
        """
        parsed = parse_sql_path(path)
        schema = parsed["schema"]
        table = parsed["table"]
        engine = self._check_factory(schema=schema, database=parsed["database"])
        self._ensure_schema(engine, schema)
        with engine.begin() as connection:
            connection.exec_driver_sql(sql)
        return schema, table

    def get_schema_from_table(self, table: str, schema: str | None = None) -> dict:
        """
        Get the schema of a SQL table.
        """
        engine = self._check_factory(schema=schema)
        inspector = inspect(engine)
        columns = inspector.get_columns(table, schema=schema)
        return get_schema_from_columns(columns)

    ##############################
    # Wrapper methods
    ##############################

    def get_engine(self, schema: str | None = None) -> Engine:
        """
        Get or create a cached SQLAlchemy engine for the database configuration.
        """
        return self._check_factory(schema=schema)

    def get_credentials(self, lowercase_keys: bool = True) -> dict:
        """
        Get database credentials as a dictionary.
        """
        return self._configurator.get_credentials(lowercase_keys=lowercase_keys)

    ##############################
    # Private I/O methods
    ##############################

    def _download_table(self, schema: str, table: str, dst: str, database: str | None = None) -> str:
        """
        Download a specific table from SQL database to Parquet file.
        """
        engine = self._check_factory(schema=schema, database=database)

        # Read the table from the database in bounded batches.
        sa_table = Table(table, MetaData(), autoload_with=engine)
        stm = select(sa_table)
        columns = list(sa_table.columns)
        column_names = [column.name for column in columns]

        def to_arrow_table(rows: Sequence[Any]) -> pa.Table:
            arrays = []
            for index, column in enumerate(columns):
                values = [row[index] for row in rows]
                arrow_type = _arrow_type_from_sqlalchemy(column.type)
                arrays.append(pa.array(values, type=arrow_type))
            return pa.Table.from_arrays(arrays, names=column_names)

        with engine.connect() as conn:
            result = conn.execution_options(stream_results=True).execute(stm)
            partitions = iter(result.partitions(_BATCH_SIZE))
            first_partition = next(partitions, None)
            if first_partition is None:
                pq.write_table(pa.Table.from_pydict({name: [] for name in column_names}), dst)
                return dst

            first_table = to_arrow_table(first_partition)
            schema = first_table.schema
            with pq.ParquetWriter(dst, schema) as writer:
                writer.write_table(first_table)
                for rows in partitions:
                    arrow_table = to_arrow_table(rows)
                    if arrow_table.schema != schema:
                        arrow_table = arrow_table.cast(schema, safe=False)
                    writer.write_table(arrow_table)
        return dst

    ##############################
    # Helper methods
    ##############################

    def _get_engine(self, connection_string: str, schema: str | None = None) -> Engine:
        """
        Get the cached SQLAlchemy engine of a schema.

        The connection string holds the credentials: when they change, the
        engine is replaced and the old one disposed, so its connections close.
        """
        connect_args = {"timeout": ENGINE_CONNECTION_TIMEOUT}
        if schema is not None:
            connect_args["startup_params"] = {"search_path": schema}
        with self._engine_lock:
            cached = self._engines.get(schema)
            if cached is not None and cached[0] == connection_string:
                return cached[1]
            engine = create_engine(
                connection_string,
                connect_args=connect_args,
                pool_pre_ping=True,
            )
            self._engines[schema] = (connection_string, engine)
        if cached is not None:
            cached[1].dispose()
        return engine

    def _check_factory(self, schema: str | None = None, database: str | None = None) -> Engine:
        """
        Return a cached engine that can connect to the database requested by the SQL URI.

        Rejected credentials are refreshed and the connection retried, before
        the operation starts: an operation failing halfway is not repeated.
        """
        for attempt in range(MAX_SQL_CONNECTION_RETRIES):
            try:
                connection_string = self._configurator.get_sql_conn_string()
                engine = self._get_engine(connection_string, schema)
                if database is not None and engine.url.database != database:
                    raise StoreError(
                        f"SQL URI database '{database}' does not match configured database '{engine.url.database}'."
                    )
                self._check_access(engine)
                return engine
            except ConfigError:
                if attempt + 1 == MAX_SQL_CONNECTION_RETRIES or not self._configurator.eval_retry():
                    raise
                logger.debug("SQL connection setup failed, retrying with refreshed credentials.")

        # Not reached: the last attempt returns or raises.
        raise StoreError("SQL connection setup ended without a result.")

    @staticmethod
    def _ensure_schema(engine: Engine, schema: str) -> None:
        """
        Create the schema a write goes to, if it does not exist.

        The check comes first because creating needs a privilege that writing
        to an existing schema does not.
        """
        if inspect(engine).has_schema(schema):
            return
        with engine.begin() as connection:
            connection.execute(CreateSchema(schema, if_not_exists=True))

    @staticmethod
    def _check_access(engine: Engine) -> None:
        """
        Open a connection to the database, raising ConfigError if it fails.
        """
        try:
            with engine.connect():
                pass
        except SQLAlchemyError as e:
            raise ConfigError(f"No access to database {engine.url}: {e}") from e
