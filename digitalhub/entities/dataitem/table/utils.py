# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from collections.abc import Callable

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._commons.utils import build_log_path_from_filename, build_log_path_from_source
from digitalhub.entities._constructors.uuid import build_uuid
from digitalhub.entities._mixin.material.utils import build_sql_path
from digitalhub.entities.dataitem.table.models import TableSchema
from digitalhub.stores.data.api import get_store
from digitalhub.utils.exceptions import StoreError
from digitalhub.utils.file_utils import eval_local_source
from digitalhub.utils.uri_utils import has_sql_scheme

if typing.TYPE_CHECKING:
    from digitalhub.entities.dataitem.table.entity import DataitemTable
    from digitalhub.utils.types import Dataframe, SourcesOrListOfSources


def read_data_sample(
    source: SourcesOrListOfSources,
    file_format: str | None = None,
    read_df_params: dict | None = None,
    engine: str | None = None,
    project: str | None = None,
) -> Dataframe:
    """
    Evaluate and load data from source or return provided data.
    """
    from digitalhub.stores.readers.data.api import get_reader_by_engine

    eval_local_source(source)
    if read_df_params is None or not isinstance(read_df_params, dict):
        read_df_params = {}
    reader = get_reader_by_engine(engine)
    read_df_params[reader.ROW_LIMIT_ARG] = 10
    store_source = source[0] if isinstance(source, list) else source
    return get_store(store_source, project).read_df(
        source,
        file_format=file_format,
        engine=engine,
        **read_df_params,
    )


def process_data_kwargs(
    project: str,
    name: str,
    data: Dataframe,
    path: str | None = None,
    source: SourcesOrListOfSources | None = None,
    filename: str | None = None,
    *,
    default_store: str | Callable[[], str] | None = None,
    **kwargs,
) -> dict:
    """
    Process and enhance specification parameters for dataitem creation.
    """
    if (source is None) == (filename is None):
        raise ValueError("Either source or filename must be provided.")

    if path is None:
        store = default_store if default_store is None or isinstance(default_store, str) else default_store()
        if store is None:
            raise ValueError("A default store is required when no output path is provided.")
        uuid = build_uuid(kwargs.get("uuid"))
        kwargs["uuid"] = uuid
        entity_type = EntityTypes.DATAITEM.value
        if source is not None:
            kwargs["path"] = build_log_path_from_source(project, entity_type, name, uuid, source, default_store=store)
        elif filename is not None:
            kwargs["path"] = build_log_path_from_filename(
                project, entity_type, name, uuid, filename, default_store=store
            )
    elif has_sql_scheme(path):
        kwargs["path"] = build_sql_path(project, path)
    else:
        kwargs["path"] = path

    from digitalhub.stores.readers.data.api import get_reader_by_object

    kwargs["schema"] = get_reader_by_object(data).get_schema(data)
    return kwargs


def build_sql_table_path(project: str, name: str, path: str | None = None) -> str:
    """
    Return the full path of a table of the project schema, named by ``path`` (``sql://<table>``) or by ``name``.
    """
    if path is None:
        path = f"sql://{name}"
    elif not has_sql_scheme(path) or "/" in path.split("://", 1)[1]:
        raise ValueError("With sql, the path can only name the table: sql://<table>.")
    return build_sql_path(project, path)


def create_sql_table(project: str, path: str, sql: str) -> TableSchema:
    """
    Create the table at ``path`` with the ``sql`` statement and return its schema.
    """
    from digitalhub.stores.data.sql.store import SqlStore

    store = get_store("sql://", project)
    if not isinstance(store, SqlStore):
        raise StoreError(f"Expected a SQL store, got {type(store).__name__}.")
    schema, table = store.create_vector_table(path, sql)
    return TableSchema.model_validate(store.get_schema_from_table(table, schema))


def post_process(
    obj: DataitemTable,
    data: Dataframe,
) -> DataitemTable:
    """
    Post-process dataitem object with additional metadata and previews.
    """
    from digitalhub.stores.readers.data.api import get_reader_by_object

    reader = get_reader_by_object(data)
    obj.status.preview = reader.get_preview(data)
    obj.update()
    return obj
