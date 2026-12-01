# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import importlib
from importlib.metadata import EntryPoint, entry_points
from typing import Any

from digitalhub.factory.enums import FactoryEnum


def import_object(path: str) -> Any:
    """
    Import an object from a ``"package.module:attribute"`` path.
    """
    module_name, _, attribute = path.partition(":")
    if not module_name or not attribute:
        raise ValueError(f"Invalid object path '{path}': expected 'package.module:attribute'.")
    module = importlib.import_module(module_name)
    try:
        return getattr(module, attribute)
    except AttributeError as e:
        raise ImportError(f"Module '{module_name}' has no attribute '{attribute}'.") from e


def list_runtime_entry_points() -> list[EntryPoint]:
    """
    List the installed runtime plugins, sorted by name.

    Each runtime declares, in the ``digitalhub.runtimes`` entry point group,
    the tuple of ``EntityPlugin`` it registers.
    """
    group = entry_points(group=FactoryEnum.RUNTIMES_ENTRY_POINT_GROUP.value)
    return sorted(group, key=lambda entry_point: entry_point.name)
