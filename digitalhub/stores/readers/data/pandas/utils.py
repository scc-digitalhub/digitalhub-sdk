# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd

from digitalhub.utils.enums import DataTypes, FileExtensions
from digitalhub.utils.exceptions import ReaderError


def map_read_function(extension: str) -> Callable:
    """
    Map file extension to Pandas read function.
    """
    match extension:
        case FileExtensions.CSV.value | FileExtensions.TXT.value | FileExtensions.FILE.value:
            return pd.read_csv
        case FileExtensions.PARQUET.value:
            return pd.read_parquet
        case FileExtensions.JSON.value:
            return pd.read_json
        case FileExtensions.EXCEL.value | FileExtensions.EXCEL_OLD.value:
            return pd.read_excel
        case _:
            raise ReaderError(f"Unsupported extension '{extension}' for reading.")


def map_write_function(extension: str) -> Callable:
    """
    Map file extension to Pandas write function.
    """
    match extension:
        case FileExtensions.CSV.value:
            return pd.DataFrame.to_csv
        case FileExtensions.PARQUET.value:
            return pd.DataFrame.to_parquet
        case _:
            raise ReaderError(f"Unsupported extension '{extension}' for writing.")


def map_type(dtype: Any) -> str:
    """
    Map Pandas data type to generic data type.
    """
    if pd.api.types.is_integer_dtype(dtype):
        return DataTypes.INTEGER.value
    if pd.api.types.is_float_dtype(dtype):
        return DataTypes.NUMBER.value
    if pd.api.types.is_bool_dtype(dtype):
        return DataTypes.BOOLEAN.value
    if pd.api.types.is_string_dtype(dtype):
        return DataTypes.STRING.value
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return DataTypes.DATETIME.value
    return DataTypes.ANY.value
