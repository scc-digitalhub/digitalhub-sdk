# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import inspect
import typing
from collections.abc import Callable
from functools import wraps
from typing import Any

if typing.TYPE_CHECKING:
    from digitalhub.entities.project._base.entity import Project


def bind_project_shortcut(
    shortcut: Callable[..., Any],
    project: Project,
    refresh_project: bool,
    validate_entity_project: bool = False,
    inject_context: bool = False,
) -> Callable[..., Any]:
    """
    Bind a shortcut to a project, removing its project parameter from the signature.

    The project goes in the ``project`` parameter or, with ``inject_context``,
    in the ``context`` one.
    """
    signature = inspect.signature(shortcut)
    injected = None
    if "project" in signature.parameters:
        injected = "project"
    elif inject_context and "context" in signature.parameters:
        injected = "context"
    project_signature = signature.replace(parameters=[p for p in signature.parameters.values() if p.name != injected])
    var_keyword = next(
        (p.name for p in project_signature.parameters.values() if p.kind is inspect.Parameter.VAR_KEYWORD), None
    )

    @wraps(shortcut)
    def bound_shortcut(*args, **kwargs):
        if "project" in kwargs:
            raise TypeError("Project-bound shortcuts do not accept a project parameter.")
        arguments = dict(project_signature.bind(*args, **kwargs).arguments)
        if validate_entity_project and getattr(arguments["entity"], "project", None) != project.name:
            raise ValueError(f"Entity to update is not in project {project.name}.")
        if var_keyword is not None:
            arguments.update(arguments.pop(var_keyword, {}))
        if injected is not None:
            arguments[injected] = project.name
        result = shortcut(**arguments)
        if refresh_project:
            project.refresh()
        return result

    bound_shortcut.__signature__ = project_signature
    bound_shortcut.__annotations__ = {
        k: v for k, v in getattr(shortcut, "__annotations__", {}).items() if k != injected
    }
    return bound_shortcut
