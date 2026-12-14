# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.context.api import get_default_store
from digitalhub.entities._commons.enums import EntityKinds, State
from digitalhub.entities._commons.utils import build_log_name_from_source, ensure_instance
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities.dataitem._base.crud import register_base_dataitem
from digitalhub.entities.dataitem.table.entity import DataitemTable
from digitalhub.entities.dataitem.table.processor import DataitemTableProcessor
from digitalhub.entities.dataitem.table.utils import (
    build_sql_table_path,
    create_sql_table,
    post_process,
    process_data_kwargs,
    read_data_sample,
)
from digitalhub.utils.enums import FileExtensions
from digitalhub.utils.generic_utils import slugify_string

if typing.TYPE_CHECKING:
    from digitalhub.utils.types import Dataframe, SourcesOrListOfSources


def log_table(
    project: str,
    source: SourcesOrListOfSources | None = None,
    data: Dataframe | None = None,
    sql: str | None = None,
    name: str | None = None,
    drop_existing: bool = False,
    path: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
    file_format: str | None = None,
    read_df_params: dict | None = None,
    engine: str | None = None,
    version: str | None = None,
    schema: dict | None = None,
    **kwargs,
) -> DataitemTable:
    """
    Log a dataitem table to the project.

    Parameters
    ----------
    project : str
        Project name.
    name : str, optional
        Entity name.
    source : SourcesOrListOfSources
        Dataitem location on local path. Alternative to data or sql.
    data : Dataframe
        Dataframe to log. Alternative to source or sql.
    sql : str
        SQL query to log. Alternative to source or data.
    drop_existing : bool, default=False
        Whether to drop existing entity with the same name.
    path : str, optional
        Destination path. If omitted, it is generated: with ``sql``, it is a
        table named after the entity in the project schema. A table in the
        project schema can be given as ``sql://<table>``, the only form
        accepted with ``sql``.
    description : str, optional
        Human-readable entity description.
    labels : list[str], optional
        Entity labels.
    file_format : str, optional
        Extension of the file source (parquet, csv, json, xlsx, txt).
    read_df_params : dict, optional
        Parameters to pass to the dataframe reader.
    engine : str | None, default=None
        Dataframe engine (pandas, polars, etc.). If omitted, the default
        available reader is used.
    version : str, optional
        Entity version.
    schema : dict, optional
        Table schema. If omitted, it is inferred from the data.
    **kwargs : dict
        Additional dataitem specification parameters.

    Returns
    -------
    DataitemTable
        Created table dataitem entity with uploaded files.

    Examples
    --------
    Create a table from a local file or dataframe:

    ```python
    import digitalhub as dh
    import pandas as pd

    table_from_source = dh.log_table(
        project="my-project",
        name="sales-from-file",
        source="./data/sales.csv",
        file_format="csv",
    )

    table_from_data = dh.log_table(
        project="my-project",
        name="sales-from-dataframe",
        data=pd.DataFrame(
            {
                "customer_id": [101, 102],
                "amount": [12.50, 8.75],
            }
        ),
    )
    ```

    Write a dataframe as the table ``sales`` of the project schema in the
    database:

    ```python
    table_in_database = dh.log_table(
        project="my-project",
        name="sales",
        data=df,
        path="sql://sales",
    )
    ```
    """

    kwargs = {
        key: value for key, value in {**kwargs, "version": version, "schema": schema}.items() if value is not None
    }

    if sum(value is not None for value in (source, data, sql)) > 1:
        raise ValueError("Either source, data, or sql must be provided.")

    if source is not None:
        filename = None
        if name is None:
            name = build_log_name_from_source(source)
        data = read_data_sample(
            source,
            file_format,
            read_df_params,
            engine,
            project=project,
        )
        kwargs = process_data_kwargs(
            project,
            name,
            data=data,
            default_store=lambda: get_default_store(project),
            path=path,
            source=source,
            filename=filename,
            **kwargs,
        )
        keep_dir_structure = kwargs.pop("keep_dir_structure", False)
        processor = ContextEntityMaterialProcessor()
        obj = processor.create_material_entity(
            DataitemTable,
            drop_existing,
            project=project,
            name=name,
            kind=EntityKinds.DATAITEM_TABLE.value,
            description=description,
            labels=labels,
            **kwargs,
        )
        processor.upload_material(obj, source, keep_dir_structure)
        return post_process(obj, data)

    if data is not None:
        if name is None:
            raise ValueError("A name is required when logging a table from a dataframe.")
        filename = slugify_string(name) + f".{FileExtensions.PARQUET.value}"
        kwargs = process_data_kwargs(
            project,
            name,
            data=data,
            default_store=lambda: get_default_store(project),
            path=path,
            source=source,
            filename=filename,
            **kwargs,
        )
        processor = ContextEntityMaterialProcessor()
        obj = processor.create_material_entity(
            DataitemTable,
            drop_existing,
            project=project,
            name=name,
            kind=EntityKinds.DATAITEM_TABLE.value,
            description=description,
            labels=labels,
            **kwargs,
        )
        processor.track_upload(
            obj, lambda: DataitemTableProcessor().write_df(obj, data, extension=FileExtensions.PARQUET.value)
        )
        return post_process(obj, data)

    if sql is not None:
        if name is None:
            raise ValueError("A name is required when logging a table from SQL.")
        processor = ContextEntityMaterialProcessor()
        obj = processor.build_material_entity(
            DataitemTable,
            project=project,
            name=name,
            kind=EntityKinds.DATAITEM_TABLE.value,
            description=description,
            labels=labels,
            path=build_sql_table_path(project, name, path),
            **kwargs,
        )
        obj.spec.schema_ = create_sql_table(project, obj.spec.path, sql)
        obj.status.state = State.READY.value
        return processor.create_built_entity(obj, drop_existing)

    raise ValueError("Either source, data, or sql must be provided.")


def register_table(
    project: str,
    source: SourcesOrListOfSources,
    name: str | None = None,
    uuid: str | None = None,
    version: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
    embedded: bool = False,
    extensions: list[dict] | None = None,
    schema: dict | None = None,
    **kwargs,
) -> DataitemTable:
    """
    Register a table dataitem entity for an existing source.

    Parameters
    ----------
    project : str
        Project name.
    source : SourcesOrListOfSources
        Path or URI of the existing table dataitem. A table in the project
        schema can be given as ``sql://<table>``.
    name : str, optional
        Entity name. If omitted, it is inferred from ``source``.
    uuid : str, optional
        Entity identifier.
    version : str, optional
        Entity version.
    description : str, optional
        Human-readable entity description.
    labels : list[str], optional
        Entity labels.
    embedded : bool, default=False
        Whether to embed the entity specification in the project specification.
    extensions : list[dict], optional
        Extensions that Core creates with the entity, as ``{name, kind, **spec}``:
        the name is optional and every other field goes in the spec.
    schema : dict, optional
        Table schema.
    **kwargs : dict
        Additional dataitem specification parameters.

    Returns
    -------
    DataitemTable
        Registered table dataitem entity.

    Examples
    --------
    Register a table that already exists in remote storage:

    ```python
    import digitalhub as dh

    dataitem = dh.register_table(
        project="my-project",
        name="registered-sales",
        source="s3://my-bucket/data/sales.parquet",
        schema={
            "fields": [
                {"name": "customer_id", "type": "integer"},
                {"name": "amount", "type": "float"},
            ]
        },
    )
    ```
    """
    dataitem = register_base_dataitem(
        project=project,
        source=source,
        entity_kind=EntityKinds.DATAITEM_TABLE.value,
        name=name,
        uuid=uuid,
        version=version,
        description=description,
        labels=labels,
        embedded=embedded,
        extensions=extensions,
        schema=schema,
        **kwargs,
    )
    return ensure_instance(dataitem, DataitemTable)
