# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path
from typing import Any

from digitalhub.stores.data._base.store import Store
from digitalhub.stores.readers.data.api import get_reader_by_engine, get_reader_by_object
from digitalhub.utils.exceptions import StoreError
from digitalhub.utils.file_utils import get_file_info_from_local
from digitalhub.utils.types import Dataframe, SourcesOrListOfSources


class LocalStore(Store):
    """
    Local store class. It implements the Store interface and provides methods to fetch and persist
    artifacts on local filesystem based storage.
    """

    ##############################
    # I/O methods
    ##############################

    def get_file_info(
        self,
        root: str,
        paths: list[tuple[str, str]],
    ) -> list[dict]:
        """
        Method to get file metadata. Files whose metadata cannot be read are left out.
        """
        infos = (get_file_info_from_local(path, src_path) for path, src_path in paths)
        return [info for info in infos if info is not None]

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
        Read DataFrame from path.
        """
        reader = get_reader_by_engine(engine)
        if isinstance(path, list):
            paths = path
        elif Path(path).is_dir():
            paths = [str(p) for p in Path(path).iterdir() if p.is_file() and not p.name.startswith(".")]
        else:
            paths = [path]
        dfs = [reader.read_df(p, self._get_extension(file_format, p), **kwargs) for p in paths]

        if not dfs:
            raise StoreError(f"No readable data files found in '{path}'.")
        if len(dfs) == 1:
            return dfs[0]

        return reader.concat_dfs(dfs)

    def write_df(self, df: Any, dst: str, extension: str | None = None, **kwargs) -> str:
        """
        Write a dataframe to a local file, as parquet unless another extension is given.
        """
        self._check_local_dst(dst)
        reader = get_reader_by_object(df)
        reader.write_df(df, dst, extension=extension, **kwargs)
        return dst
