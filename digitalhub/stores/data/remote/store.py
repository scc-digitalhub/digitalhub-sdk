# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

import requests

from digitalhub.stores.client.common.config import get_client_config
from digitalhub.stores.data._base.store import Store
from digitalhub.utils.exceptions import StoreError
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
        # Handle destination
        if dst is None:
            dst = self._build_temp()
        else:
            self._check_local_dst(str(dst))

        if dst.suffix == "":
            dst = dst / "data.file"

        self._check_overwrite(dst, overwrite)
        self._build_path(dst)

        return self._download_file(src, dst, overwrite)

    def get_file_info(
        self,
        root: str,
        paths: list[tuple[str, str]],
    ) -> list[dict]:
        """
        Get file information from HTTP(s) storage.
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
        reader = self._get_reader(engine)
        extension = self._head_extension(path, file_format)
        return reader.read_df(path, extension, **kwargs)

    ##############################
    # Helper methods
    ##############################

    def _download_file(self, url: str, dst: Path, overwrite: bool) -> str:
        """
        Method to download a file from a given url.
        """
        with requests.get(
            url,
            stream=True,
            timeout=get_client_config().http_timeout,
            allow_redirects=True,
        ) as r:
            r.raise_for_status()
            with open(dst, "wb") as f:
                f.writelines(r.iter_content(chunk_size=8192))
        return str(dst)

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
