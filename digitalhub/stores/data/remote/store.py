# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

import requests

from digitalhub.stores.client.common.config import get_client_config
from digitalhub.stores.data._base.store import Store
from digitalhub.stores.readers.data.api import get_reader_by_engine
from digitalhub.utils.exceptions import StoreError
from digitalhub.utils.generic_utils import requests_chunk_download
from digitalhub.utils.types import Dataframe, SourcesOrListOfSources


class RemoteStore(Store):
    """
    HTTP store class. It implements the Store interface and provides methods to fetch
    artifacts from remote HTTP based storage.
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
        Download artifacts from storage.
        """
        self._check_local_dst(str(dst))
        if dst.suffix == "":
            dst = dst / "data.file"

        self._check_overwrite(dst, overwrite)
        dst.parent.mkdir(parents=True, exist_ok=True)
        requests_chunk_download(src, dst, timeout=get_client_config().http_timeout)
        return str(dst)

    def get_file_info(
        self,
        root: str,
        paths: list[tuple[str, str]],
    ) -> list[dict]:
        """
        File metadata is not tracked for HTTP(s) sources.
        """
        return []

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
        Read DataFrame from path. A remote path is a single URL.
        """
        if isinstance(path, list):
            raise StoreError("Remote store reads a single URL, not a list of sources.")
        reader = get_reader_by_engine(engine)
        extension = self._head_extension(path, file_format)
        return reader.read_df(path, extension, **kwargs)

    ##############################
    # Helper methods
    ##############################

    def _head_extension(self, url: str, file_format: str | None = None) -> str:
        """
        Method to get the extension of a file from a given url.
        """
        if file_format is not None:
            return file_format

        r = requests.head(url, timeout=get_client_config().http_timeout)
        r.raise_for_status()
        content_type = r.headers["content-type"]
        if "text" in content_type:
            return "csv"
        raise ValueError("Content type not supported.")
