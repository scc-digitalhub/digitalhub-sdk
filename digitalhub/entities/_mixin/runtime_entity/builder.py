# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import dataclass

from digitalhub.utils.exceptions import EntityError


@dataclass
class KindAction:
    """A task or run kind and the action it performs."""

    kind: str
    action: str


class RuntimeEntityBuilder:
    """
    Helper builder for executable entities and their task/run mapping.
    """

    EXECUTABLE_KIND: str
    TASKS_KINDS: list[KindAction]
    RUN_KINDS: list[KindAction]
    # False for the generic builders: task and run builds then skip the kind checks.
    VALIDATE_RUNTIME_ATTRIBUTES = True

    def get_action_from_task_kind(self, kind: str) -> str:
        """
        Get action from task kind.
        """
        for task in self.TASKS_KINDS:
            if task.kind == kind:
                return task.action
        msg = f"Task kind {kind} not allowed."
        raise EntityError(msg)

    def get_task_kind_from_action(self, action: str) -> str:
        """
        Get task kind from action.
        """
        for task in self.TASKS_KINDS:
            if task.action == action:
                return task.kind
        msg = f"Action {action} not allowed."
        raise EntityError(msg)

    def get_run_kind_from_action(self, action: str) -> str:
        """
        Get run kind from action.
        """
        for run in self.RUN_KINDS:
            if run.action == action:
                return run.kind
        msg = f"Action {action} not allowed."
        raise EntityError(msg)

    def get_executable_kind(self) -> str:
        """
        Get executable kind.
        """
        return self.EXECUTABLE_KIND

    def get_all_kinds(self) -> list[str]:
        """
        Get all kinds.
        """
        task_kinds = [i.kind for i in self.TASKS_KINDS]
        run_kinds = [i.kind for i in self.RUN_KINDS]
        return [self.EXECUTABLE_KIND, *run_kinds, *task_kinds]
