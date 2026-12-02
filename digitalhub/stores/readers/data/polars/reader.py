# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from io import BytesIO
from typing import IO, Any

import polars as pl
from polars.exceptions import ComputeError

from digitalhub.stores.readers.data._base.reader import DataframeReader
from digitalhub.stores.readers.data.polars.utils import (
    map_read_function,
    map_type,
    map_write_function,
)
from digitalhub.utils.data_utils import build_preview, check_preview_size
from digitalhub.utils.enums import FileExtensions
from digitalhub.utils.exceptions import ReaderError
from digitalhub.utils.generic_utils import dump_json


class DataframeReaderPolars(DataframeReader):
    """
    Polars reader class.
    """

    DATAFRAME_CLASS = pl.DataFrame
    ROW_LIMIT_ARG = "n_rows"

    ##############################
    # Read methods
    ##############################

    def read_df(self, path_or_buffer: str | IO, extension: str, **kwargs) -> pl.DataFrame:
        """
        Read DataFrame from path or buffer.
        """
        limit = None
        # read_json and read_excel have no row limit: cut after reading.
        if extension in (FileExtensions.JSON.value, FileExtensions.EXCEL.value, FileExtensions.EXCEL_OLD.value):
            limit = kwargs.pop(self.ROW_LIMIT_ARG, None)

        read_function = map_read_function(extension)
        try:
            df = read_function(path_or_buffer, **kwargs)
        except ComputeError as e:
            raise ReaderError(f"Error reading data with Polars: {e!s}") from e
        except Exception as e:
            raise ReaderError(f"Unexpected error reading data with Polars: {e!s}") from e

        if limit is not None:
            return df.head(limit)
        return df

    def read_table(self, sql: str, engine: Any, **kwargs) -> pl.DataFrame:
        """
        Read table from db.
        """
        return pl.read_database(query=sql, connection=engine, **kwargs)

    ##############################
    # Write methods
    ##############################

    def write_df(
        self,
        df: pl.DataFrame,
        dst: str | BytesIO,
        extension: str | None = None,
        **kwargs,
    ) -> None:
        """
        Write DataFrame, as parquet unless another extension is given.
        """
        if extension is None:
            extension = FileExtensions.PARQUET.value
        write_function = map_write_function(extension)
        try:
            write_function(df, dst, **kwargs)
        except ComputeError as e:
            raise ReaderError(f"Error writing data with Polars: {e!s}") from e
        except Exception as e:
            raise ReaderError(f"Unexpected error writing data with Polars: {e!s}") from e

    @staticmethod
    def write_table(df: pl.DataFrame, table: str, engine: Any, schema: str | None = None, **kwargs) -> None:
        """
        Write DataFrame as table.
        """
        if "if_exists" in kwargs:
            kwargs["if_table_exists"] = kwargs.pop("if_exists")
        kwargs.pop("index", None)

        target_table = f"{schema}.{table}" if schema else table
        df.write_database(table_name=target_table, connection=engine, **kwargs)

    ##############################
    # Utils
    ##############################

    @staticmethod
    def concat_dfs(dfs: list[pl.DataFrame]) -> pl.DataFrame:
        """
        Concatenate a list of DataFrames.
        """
        return pl.concat(dfs)

    @staticmethod
    def get_schema(df: pl.DataFrame) -> dict:
        """
        Return the table schema of a DataFrame, as {"fields": [{"name": ..., "type": ...}]}.
        """
        return {
            "fields": [{"name": str(column_name), "type": map_type(dtype)} for column_name, dtype in df.schema.items()]
        }

    @staticmethod
    def get_preview(df: pl.DataFrame) -> dict:
        """
        Return the preview of the first 10 rows of a DataFrame, or an empty dict if it is too large.
        """
        preview = build_preview(df.columns, df.head(10).rows(), df.height)
        return check_preview_size(json.loads(dump_json(preview)))
