# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, Generic

from typing_extensions import TypeVar

from digitalhub.context.api import get_context
from digitalhub.entities._commons.keys import EntityRef
from digitalhub.factory.entity import entity_factory
from digitalhub.utils.exceptions import EntityError
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from pathlib import Path

    from digitalhub.entities.run._base.entity import Run
    from digitalhub.entities.run._base.spec import RunSpec

logger = get_logger(__name__)

RunSpecT = TypeVar("RunSpecT", bound="RunSpec", default="RunSpec")


class Runtime(ABC, Generic[RunSpecT]):
    """
    Base class of the runtimes, which execute runs.

    A runtime turns a run into an actual execution, through libraries, code or
    external tools. It declares the spec of the runs it executes, for example
    ``Runtime[RunSpecDbtRun]``.
    """

    def __init__(self, project: str) -> None:
        self.project = project

    def build(self, executable: dict, task: dict, run: dict) -> dict:
        """
        Build run specification from executable, task and run configurations.
        """
        return {
            **executable.get("spec", {}),
            **task.get("spec", {}),
            **run.get("spec", {}),
        }

    @abstractmethod
    def run(self, run: Run[RunSpecT]) -> dict:
        """
        Execute a run.
        """

    ##############################
    # Private methods
    ##############################

    def _validate_task(self, run: Run) -> str:
        """
        Return the action of the run's task, as declared by the builder of the task kind.

        Raise RuntimeError if the task in the run spec is malformed or its kind is not registered.
        """
        try:
            task_kind = EntityRef.parse(run.spec.task).kind
        except ValueError:
            msg = "Malformed run spec."
            logger.exception(msg)
            raise RuntimeError(msg)

        try:
            return entity_factory.get_action_from_task_kind(task_kind, task_kind)
        except EntityError:
            msg = f"Task {task_kind} not allowed."
            logger.exception(msg)
            raise RuntimeError(msg)

    def _working_dir(self, name: str) -> Path:
        """
        Get a working directory of the runtime, in the root of the project context.
        """
        path = get_context(self.project).root / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def _execute(func: Callable, *args, **kwargs) -> Any:
        """
        Execute a function with provided arguments safely.
        """
        try:
            return func(*args, **kwargs)
        except Exception as e:
            msg = f"Function execution failed: {type(e).__name__}: {e}"
            logger.exception(msg)
            raise RuntimeError(msg) from e
