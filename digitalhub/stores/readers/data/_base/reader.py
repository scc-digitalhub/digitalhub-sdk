# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import IO, Any


class DataframeReader(ABC):
    """
    Dataframe reader abstract class.
    """

    DATAFRAME_CLASS: type
    # Name of the row limit argument of the read functions.
    ROW_LIMIT_ARG: str

    ##############################
    # Read methods
    ##############################

    @abstractmethod
    def read_df(self, path_or_buffer: str | IO, extension: str, **kwargs) -> Any:
        """
        Read DataFrame from path or buffer.
        """

    @abstractmethod
    def read_table(self, *args, **kwargs) -> Any:
        """
        Read table from db.
        """

    ##############################
    # Write methods
    ##############################

    @abstractmethod
    def write_df(self, df: Any, dst: Any, extension: str | None = None, **kwargs) -> None:
        """
        Method to write a dataframe to a file.
        """

    @staticmethod
    @abstractmethod
    def write_table(df: Any, table: str, engine: Any, schema: str | None = None, **kwargs) -> None:
        """
        Write DataFrame as table.
        """

    ##############################
    # Utils
    ##############################

    @staticmethod
    @abstractmethod
    def get_schema(df: Any) -> Any:
        """
        Return the table schema of a DataFrame, as {"fields": [{"name": ..., "type": ...}]}.
        """

    @staticmethod
    @abstractmethod
    def get_preview(df: Any) -> Any:
        """
        Return the preview of the first 10 rows of a DataFrame, or an empty dict if it is too large.
        """

    @staticmethod
    @abstractmethod
    def concat_dfs(dfs: list[Any]) -> Any:
        """
        Concatenate a list of DataFrames.
        """
