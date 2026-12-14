# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any

from digitalhub.entities._commons.utils import refresh_decorator
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities.dataitem._base.entity import Dataitem
from digitalhub.entities.dataitem._base.status import DataitemStatus
from digitalhub.entities.dataitem.table.processor import DataitemTableProcessor
from digitalhub.entities.dataitem.table.spec import DataitemSpecTable


class DataitemTable(Dataitem[DataitemSpecTable, DataitemStatus]):
    """
    DataitemTable class.
    """

    @refresh_decorator
    def as_df(
        self,
        file_format: str | None = None,
        engine: str | None = None,
        **kwargs,
    ) -> Any:
        """
        Read dataitem file (csv or parquet) as a DataFrame from spec.path.
        It's possible to pass additional arguments to the this function. These
        keyword arguments will be passed to the DataFrame reader function such as
        pandas's read_csv or read_parquet.

        Parameters
        ----------
        file_format : str
            Format of the file to read. By default, it will be inferred from
            the extension of the file.
        engine : str | None
            Dataframe framework. If omitted, the default available reader is used.
        **kwargs : dict
            Keyword arguments passed to the read_df function.

        Returns
        -------
        Any
            DataFrame.
        """
        return DataitemTableProcessor().read_df(self, file_format, engine, **kwargs)

    @refresh_decorator
    def write_df(
        self,
        df: Any,
        extension: str | None = None,
        **kwargs,
    ) -> str:
        """
        Write DataFrame as parquet/csv/table into dataitem spec.path.
        keyword arguments will be passed to the DataFrame reader function such as
        pandas's to_csv or to_parquet.
        Note that by default the index is dropped when writing the dataframe. To
        keep the index, you can pass index=True as a keyword argument.
        If the dataitem path is a SQL scheme, the dataframe will be written to the
        table specified in the path (sql://<database>/<schema>/<table>).
        As with upload(), the dataitem is UPLOADING while the dataframe is
        written, then READY with the written file in its status, or ERROR if
        the write fails.

        Parameters
        ----------
        df : Any
            DataFrame to write.
        extension : str
            Extension of the file (supported parquet and csv). Defaults to parquet.
        **kwargs : dict
            Keyword arguments passed to the write_df function.

        Returns
        -------
        str
            Path to the written dataframe.

        Raises
        ------
        EntityError
            If the dataframe cannot be written.

        Examples
        --------
        >>> import digitalhub as dh
        >>> import pandas as pd
        >>>
        >>> p = dh.get_project("my_project")
        >>> df = pd.read_df("data/my_data.csv")
        >>> di = p.new_dataitem(
        ...     name="my_dataitem",
        ...     kind="table",
        ...     path="s3://my-bucket/my-data.parquet",
        ... )
        >>> di.write_df(
        ...     df,
        ...     extension="parquet",
        ...     index=True,
        ... )
        's3://my-bucket/my-data.parquet'
        """
        return ContextEntityMaterialProcessor().track_upload(
            self, lambda: DataitemTableProcessor().write_df(self, df, extension=extension, **kwargs)
        )
