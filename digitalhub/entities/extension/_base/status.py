# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._mixin.generic.status import GenericStatus


class ExtensionStatus(GenericStatus):
    """Status of an extension: the fields of its kind, and its files."""

    files: list[dict] | None = None
