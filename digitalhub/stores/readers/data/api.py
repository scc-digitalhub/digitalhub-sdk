# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.utils.exceptions import ReaderError

if typing.TYPE_CHECKING:
    from digitalhub.stores.readers.data._base.reader import DataframeReader
    from digitalhub.utils.types import Dataframe


def _installed_readers() -> dict[str, type[DataframeReader]]:
    """Return the readers of the installed engines, imported on first use; ReaderError if there are none."""
    from digitalhub.stores.readers.data.factory import readers

    if not readers:
        raise ReaderError("No dataframe readers are installed. Install 'digitalhub[pandas]' or 'digitalhub[polars]'.")
    return readers


def get_reader_by_engine(engine: str | None = None) -> DataframeReader:
    """
    Return the reader of an engine, or of the first installed engine (pandas, then polars) when none is given.
    """
    readers = _installed_readers()
    if engine is None:
        engine = next(iter(readers))
    try:
        return readers[engine]()
    except KeyError:
        raise ReaderError(f"Unsupported dataframe engine: '{engine}'. Supported engines: {list(readers)}")


def get_reader_by_object(obj: Dataframe) -> DataframeReader:
    """
    Return the reader that handles the type of a dataframe.
    """
    readers = _installed_readers()
    for reader in readers.values():
        if isinstance(obj, reader.DATAFRAME_CLASS):
            return reader()
    raise ReaderError(f"Unsupported dataframe type: '{obj}'. Supported dataframes: {list(readers)}")


def get_supported_dataframes() -> list[Dataframe]:
    """
    Return the dataframe classes of the installed engines.
    """
    from digitalhub.stores.readers.data.factory import readers

    return [reader.DATAFRAME_CLASS for reader in readers.values()]
