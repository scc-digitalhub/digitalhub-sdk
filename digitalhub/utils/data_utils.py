# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.utils.generic_utils import dump_json


def prepare_data(data: list[list]) -> list[list]:
    """
    Take the first 10 rows and turn them into columns.
    """
    return [list(column) for column in zip(*data[:10])]


def prepare_preview(columns: list, data: list[list]) -> list[dict]:
    """
    Pair each column name with its values, leaving out columns with memoryview values.
    """
    if len(columns) != len(data):
        raise ValueError("Column names and data must have the same length")
    preview = [{"name": column, "value": values} for column, values in zip(columns, data)]
    excluded = {col["name"] for col in preview if any(isinstance(v, memoryview) for v in col["value"])}
    return [col for col in preview if col["name"] not in excluded]


def check_preview_size(preview: dict) -> dict:
    """
    Check preview size. If it's too big, return empty dict.
    """
    if len(dump_json(preview)) >= 64000:
        return {}
    return preview


def finalize_preview(preview: list[dict], rows_count: int) -> dict:
    """
    Finalize preview.
    """
    return {"cols": preview, "rows": rows_count}
