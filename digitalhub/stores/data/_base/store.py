# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from digitalhub.utils.exceptions import StoreError
from digitalhub.utils.types import SourcesOrListOfSources
from digitalhub.utils.uri_utils import has_local_scheme


class Store(ABC):
    """
    Store abstract class.
    """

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
        Download material entity from storage.
        """
        raise StoreError(f"{type(self).__name__} does not support download")

    def upload(
        self,
        src: SourcesOrListOfSources,
        dst: str,
        keep_dir_structure: bool = False,
    ) -> list[tuple[str, str]]:
        """
        Upload material entity to storage.
        """
        raise StoreError(f"{type(self).__name__} does not support upload")

    @abstractmethod
    def get_file_info(
        self,
        root: str,
        paths: list[tuple[str, str]],
    ) -> list[dict]:
        """
        Method to get file metadata.
        """

    ##############################
    # Datastore methods
    ##############################

    def read_df(
        self,
        path: SourcesOrListOfSources,
        file_format: str | None = None,
        engine: str | None = None,
        **kwargs,
    ) -> Any:
        """
        Read DataFrame from path.
        """
        raise StoreError(f"{type(self).__name__} does not support read_df")

    def write_df(
        self,
        df: Any,
        dst: str,
        extension: str | None = None,
        **kwargs,
    ) -> str:
        """
        Write DataFrame as parquet or csv.
        """
        raise StoreError(f"{type(self).__name__} does not support write_df")

    ##############################
    # Helpers methods
    ##############################

    def _check_local_src(self, src: str) -> None:
        """
        Check if the source path is local.
        """
        if not has_local_scheme(src):
            raise StoreError(f"Source '{src}' is not a local path.")

    def _check_local_dst(self, dst: str) -> None:
        """
        Check if the destination path is local.
        """
        if not has_local_scheme(dst):
            raise StoreError(f"Destination '{dst}' is not a local path.")

    def _check_overwrite(self, dst: Path, overwrite: bool) -> None:
        """
        Check if destination path exists for overwrite.
        """
        if dst.exists() and not overwrite:
            raise StoreError(f"Destination {dst!s} already exists.")

    @staticmethod
    def _get_extension(extension: str | None, path: str) -> str:
        """
        Return the given extension, or the one of the path.
        """
        if extension is not None:
            return extension
        return Path(path).suffix.removeprefix(".")
