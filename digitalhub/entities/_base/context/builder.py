# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from typing_extensions import TypeVar

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity

# Context entity a builder builds, for the builders of the versioned and
# unversioned entities. Covariant, like ``EntityT_co`` of ``EntityBuilder``.
ContextEntityT_co = TypeVar("ContextEntityT_co", bound="ContextEntity", default="ContextEntity", covariant=True)
