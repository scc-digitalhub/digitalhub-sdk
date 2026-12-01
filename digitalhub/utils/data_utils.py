# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from digitalhub.utils.generic_utils import dump_json


def build_preview(columns: list[str], rows: Sequence[Sequence[Any]], rows_count: int) -> dict:
    """
    Build a table preview from the column names and the first 10 rows, leaving out columns with memoryview values.
    """
    values = [list(column) for column in zip(*rows[:10])]
    if len(columns) != len(values):
        raise ValueError("Column names and data must have the same length")
    cols = [{"name": column, "value": column_values} for column, column_values in zip(columns, values)]
    excluded = {col["name"] for col in cols if any(isinstance(v, memoryview) for v in col["value"])}
    return {"cols": [col for col in cols if col["name"] not in excluded], "rows": rows_count}


def check_preview_size(preview: dict) -> dict:
    """
    Check preview size. If it's too big, return empty dict.
    """
    if len(dump_json(preview)) >= 64000:
        return {}
    return preview
