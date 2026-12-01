# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from collections.abc import Callable

import polars as pl

from digitalhub.utils.enums import DataTypes, FileExtensions
from digitalhub.utils.generic_utils import CustomJsonEncoder


def serialize_deserialize_preview(preview: dict) -> dict:
    """
    Round-trip the preview through JSON, so it holds only JSON types.
    """
    return json.loads(json.dumps(preview, cls=CustomJsonEncoder))


def map_read_function(extension: str) -> Callable:
    """
    Map file extension to Polars read function.
    """
    match extension:
        case FileExtensions.CSV.value:
            return pl.read_csv
        case FileExtensions.PARQUET.value:
            return pl.read_parquet
        case FileExtensions.JSON.value:
            return pl.read_json
        case FileExtensions.EXCEL.value | FileExtensions.EXCEL_OLD.value:
            return pl.read_excel
        case FileExtensions.TXT.value | FileExtensions.FILE.value:
            return pl.read_csv
        case _:
            raise ValueError(f"Unsupported file extension: {extension}")


def map_write_function(extension: str) -> Callable:
    """
    Map file extension to Polars write function.
    """
    match extension:
        case FileExtensions.CSV.value:
            return pl.DataFrame.write_csv
        case FileExtensions.PARQUET.value:
            return pl.DataFrame.write_parquet
        case _:
            raise ValueError(f"Unsupported file extension: {extension}")


def map_type(dtype: pl.DataType) -> str:
    """
    Map Polars data type to generic data type.
    """
    match dtype:
        case pl.Int8 | pl.Int16 | pl.Int32 | pl.Int64 | pl.UInt8 | pl.UInt16 | pl.UInt32 | pl.UInt64:
            return DataTypes.INTEGER.value
        case pl.Float32 | pl.Float64 | pl.Decimal:
            return DataTypes.NUMBER.value
        case pl.Boolean:
            return DataTypes.BOOLEAN.value
        case pl.Date | pl.Datetime:
            return DataTypes.DATETIME.value
        case pl.Utf8 | pl.Object:
            return DataTypes.STRING.value
        case _:
            return DataTypes.ANY.value
