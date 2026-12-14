# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field, ValidationInfo, model_validator
from typing_extensions import Self

from digitalhub.entities._base._base.section import SectionModel, is_building
from digitalhub.utils.exceptions import EntityError
from digitalhub.utils.generic_utils import encode_string


class SourceCode(SectionModel):
    """Base source code model for executables; source, language and handler are checked when built."""

    DEFAULT_LANG: ClassVar[str | None] = None
    LANGS: ClassVar[tuple[str, ...] | None] = None
    REQUIRE_SOURCE: ClassVar[bool] = True

    source: str | None = None
    code: str | None = Field(default=None, exclude=True)
    base64: str | None = None
    lang: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_source_inputs(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        normalized = dict(data)
        if normalized.get("code") is not None and normalized.get("code_src") is not None:
            raise EntityError("Only one of 'code' or 'code_src' can be provided.")
        if "code_src" in normalized and normalized.get("source") is None:
            normalized["source"] = normalized.pop("code_src")
        else:
            normalized.pop("code_src", None)

        if normalized.get("lang") is None and cls.DEFAULT_LANG is not None:
            normalized["lang"] = cls.DEFAULT_LANG

        code = normalized.get("code")
        if isinstance(code, str):
            normalized["base64"] = encode_string(normalized.pop("code"))

        return normalized

    @model_validator(mode="after")
    def _validate_source_presence(self, info: ValidationInfo) -> Self:
        if is_building(info) and self.REQUIRE_SOURCE and self.source is None and self.base64 is None:
            raise EntityError("Source must be provided.")
        return self

    @model_validator(mode="after")
    def _validate_lang(self, info: ValidationInfo) -> Self:
        if is_building(info) and self.LANGS is not None and self.lang not in self.LANGS:
            raise EntityError(f"Language must be one of: {', '.join(self.LANGS)}.")
        return self


class HandlerSourceCode(SourceCode):
    """Source code model with an entrypoint handler."""

    REQUIRE_HANDLER: ClassVar[bool] = False

    handler: str | None = None

    @model_validator(mode="after")
    def _validate_handler_presence(self, info: ValidationInfo) -> Self:
        if is_building(info) and self.REQUIRE_HANDLER and not self.handler:
            raise EntityError("Handler must be provided.")
        return self
