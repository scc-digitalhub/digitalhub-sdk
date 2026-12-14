# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from digitalhub.entities._base._base.section import SectionModel


class FieldType(Enum):
    """
    Field type enum.
    """

    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    OBJECT = "object"
    ARRAY = "array"
    DATE = "date"
    TIME = "time"
    DATETIME = "datetime"
    YEAR = "year"
    YEARMONTH = "yearmonth"
    DURATION = "duration"
    GEOPOINT = "geopoint"
    GEOJSON = "geojson"
    ANY = "any"


class TableSchemaFieldEntry(SectionModel):
    """
    Table schema field entry model.
    """

    name: str
    """Field name."""

    type_: FieldType = Field(alias="type")
    """Field type."""

    title: str | None = None
    """Field title."""

    format_: str | None = Field(default=None, alias="format")
    """Field format."""

    example: str | None = None
    """Field example."""

    description: str | None = None
    """Field description."""

    constraints: dict[str, Any] | None = None
    """Field constraints, such as ``minimum`` or ``enum``."""


class TableSchema(SectionModel):
    """
    Table schema model.
    """

    fields: list[TableSchemaFieldEntry]
