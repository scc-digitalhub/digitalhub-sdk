# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from digitalhub.stores.readers.data._base.reader import DataframeReader

readers: dict[str, type[DataframeReader]] = {}

try:
    from digitalhub.stores.readers.data.pandas.reader import DataframeReaderPandas

    readers["pandas"] = DataframeReaderPandas
except ImportError:
    pass

try:
    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    readers["polars"] = DataframeReaderPolars
except ImportError:
    pass
