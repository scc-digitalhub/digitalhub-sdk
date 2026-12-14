# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    ValidationInfo,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)
from typing_extensions import Self

from digitalhub.utils.generic_utils import dump_json

BUILD_CONTEXT = {"build": True}
"""Validation context of the models built from user parameters, which are checked strictly."""


def is_building(info: ValidationInfo) -> bool:
    """Return whether the model is validated with ``BUILD_CONTEXT``."""
    return bool(info.context and info.context.get("build"))


class CoreDataModel(BaseModel):
    """
    Base class for the models that hold data read from Core.

    Unknown fields are kept, so fields added by a newer Core survive a read
    followed by a save. An enum value unknown to the SDK is kept as read, and
    rejected only when the model is built from user parameters.
    """

    model_config = ConfigDict(extra="allow", use_enum_values=True)

    @field_validator("*", mode="wrap")
    @classmethod
    def _keep_enum_values_core_adds(
        cls, value: Any, handler: ValidatorFunctionWrapHandler, info: ValidationInfo
    ) -> Any:
        try:
            return handler(value)
        except ValidationError as error:
            if is_building(info) or any(detail["type"] != "enum" for detail in error.errors()):
                raise
            return value


class SectionModel(CoreDataModel):
    """
    Base class for the models nested in a section, such as volumes or sources.

    Unknown fields are kept when read from Core, and rejected when the model is
    built from user parameters.
    """

    @model_validator(mode="after")
    def _reject_unknown_fields_when_building(self, info: ValidationInfo) -> Self:
        if is_building(info) and self.model_extra:
            names = ", ".join(sorted(self.model_extra))
            raise ValueError(f"Unexpected field(s) for {type(self).__name__}: {names}")
        return self


class EntitySection(CoreDataModel):
    """
    Base class for the metadata, spec and status of an entity.

    Unknown fields are kept, so fields added by a newer backend survive
    a read followed by a save.
    """

    @classmethod
    def from_dict(cls, obj: dict) -> Self:
        """Build the section from a dictionary."""
        return cls.model_validate(obj)

    def to_dict(self) -> dict:
        """Return the section as a dictionary, without empty fields."""
        return self.model_dump(by_alias=True, exclude_none=True)

    def to_json(self) -> str:
        """Return the section as JSON."""
        return dump_json(self.to_dict())

    def __repr__(self) -> str:
        return str(self.to_dict())
