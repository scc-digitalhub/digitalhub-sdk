# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import Any

from digitalhub.utils.exceptions import BuilderError

if typing.TYPE_CHECKING:
    from digitalhub.runtimes._base import Runtime


class RuntimeBuilder:
    """
    Builds the runtime of a kind; subclasses set ``RUNTIME_CLASS`` to the class to build.
    """

    # Any: each runtime declares the spec of its runs.
    RUNTIME_CLASS: type[Runtime[Any]]

    def __init__(self) -> None:
        """
        Initialize a RuntimeBuilder instance.
        """
        if getattr(self, "RUNTIME_CLASS", None) is None:
            raise BuilderError("RUNTIME_CLASS must be set")

    def build(self, project: str, *args, **kwargs) -> Runtime:
        """
        Build a runtime object.
        """
        return self.RUNTIME_CLASS(project, *args, **kwargs)
