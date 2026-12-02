# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from io import BytesIO
from typing import IO, Any

import numpy as np
import pandas as pd

from digitalhub.stores.readers.data._base.reader import DataframeReader
from digitalhub.stores.readers.data.pandas.utils import (
    map_read_function,
    map_type,
    map_write_function,
)
from digitalhub.utils.data_utils import build_preview, check_preview_size
from digitalhub.utils.enums import FileExtensions
from digitalhub.utils.exceptions import ReaderError
from digitalhub.utils.generic_utils import dump_json


class DataframeReaderPandas(DataframeReader):
    """
    Pandas reader class.
    """

    DATAFRAME_CLASS = pd.DataFrame
    ROW_LIMIT_ARG = "nrows"

    ##############################
    # Read methods
    ##############################

    def read_df(self, path_or_buffer: str | IO, extension: str, **kwargs) -> pd.DataFrame:
        """
        Read DataFrame from path or buffer.
        """
        limit = None
        # read_parquet has no row limit, read_json only for JSON lines: cut after reading.
        if extension in (FileExtensions.PARQUET.value, FileExtensions.JSON.value):
            limit = kwargs.pop(self.ROW_LIMIT_ARG, None)

        read_function = map_read_function(extension)
        try:
            df = read_function(path_or_buffer, **kwargs)
        except Exception as e:
            raise ReaderError(f"Unable to read '{extension}' data: {e!s}") from e

        if limit is not None:
            return df.head(limit)
        return df

    def read_table(self, sql: str, engine: Any, **kwargs) -> pd.DataFrame:
        """
        Read table from db.
        """
        return pd.read_sql(sql=sql, con=engine, **kwargs)

    ##############################
    # Write methods
    ##############################

    def write_df(
        self,
        df: pd.DataFrame,
        dst: str | BytesIO,
        extension: str | None = None,
        **kwargs,
    ) -> None:
        """
        Write DataFrame, as parquet unless another extension is given.
        """
        if extension is None:
            extension = FileExtensions.PARQUET.value
        kwargs.setdefault("index", False)
        return map_write_function(extension)(df, dst, **kwargs)

    @staticmethod
    def write_table(df: pd.DataFrame, table: str, engine: Any, schema: str | None = None, **kwargs) -> None:
        """
        Write DataFrame as table.
        """
        kwargs.setdefault("index", False)
        df.to_sql(table, engine, schema=schema, **kwargs)

    ##############################
    # Utils
    ##############################

    @staticmethod
    def concat_dfs(dfs: list[pd.DataFrame]) -> pd.DataFrame:
        """
        Concatenate a list of DataFrames.
        """
        return pd.concat(dfs, ignore_index=True)

    @staticmethod
    def get_schema(df: pd.DataFrame) -> dict:
        """
        Return the table schema of a DataFrame, as {"fields": [{"name": ..., "type": ...}]}.
        """
        return {
            "fields": [{"name": str(column_name), "type": map_type(dtype)} for column_name, dtype in df.dtypes.items()]
        }

    @staticmethod
    def get_preview(df: pd.DataFrame) -> dict:
        """
        Return the preview of the first 10 rows of a DataFrame, or an empty dict if it is too large.
        """
        columns = [str(col) for col in df.columns]
        head = df.head(10).replace({np.nan: None})
        preview = build_preview(columns, head.values.tolist(), df.shape[0])
        return check_preview_size(json.loads(dump_json(preview)))
