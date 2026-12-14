# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._mixin.generic.spec import GenericSpec


class ExtensionSpec(GenericSpec):
    """Spec of an extension: the fields of its kind, and the path of its files, which Core reads for every kind."""

    path: str | None = None
