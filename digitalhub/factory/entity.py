# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.factory.enums import BuilderMethodsEnum
from digitalhub.factory.registry import registry
from digitalhub.utils.exceptions import BuilderError

if typing.TYPE_CHECKING:
    from digitalhub.entities._base.context.entity import ContextEntity
    from digitalhub.entities._base.entity.spec import Spec
    from digitalhub.entities._base.entity.status import Status


class EntityFactory:
    """
    Factory for creating and managing entity builders.
    """

    def _call_builder_method(self, kind: str, method_name: str, *args, **kwargs):
        """
        Helper method to get a builder and call a method on it.
        """
        builder = registry.get_entity_builder(kind)
        return getattr(builder, method_name)(*args, **kwargs)

    def build_entity_from_params(self, entity_type: str | None = None, **kwargs) -> ContextEntity:
        """
        Build an entity from parameters.
        """
        kind = self._get_kind(**kwargs)
        builder = registry.get_entity_builder(kind, entity_type=entity_type)
        return builder.build(**kwargs)

    def build_entity_from_dict(self, obj: dict, entity_type: str | None = None) -> ContextEntity:
        """
        Build an entity from a dictionary.
        """
        kind = self._get_kind(**obj)
        builder = registry.get_entity_builder(kind, entity_type=entity_type)
        return builder.from_dict(obj)

    def build_spec(self, kind_to_build_from: str, **kwargs) -> Spec:
        """
        Build an entity spec.
        """
        return self._call_builder_method(kind_to_build_from, BuilderMethodsEnum.BUILD_SPEC.value, **kwargs)

    def build_status(self, kind_to_build_from: str, **kwargs) -> Status:
        """
        Build an entity status.
        """
        return self._call_builder_method(
            kind_to_build_from,
            BuilderMethodsEnum.BUILD_STATUS.value,
            **kwargs,
        )

    def get_entity_type_from_kind(self, kind: str) -> str:
        """
        Return the entity type of a kind.
        """
        return self._call_builder_method(kind, BuilderMethodsEnum.GET_ENTITY_TYPE.value)

    def get_executable_kind(self, kind: str) -> str:
        """
        Return the kind of the executable that a kind belongs to.
        """
        return self._call_builder_method(kind, BuilderMethodsEnum.GET_EXECUTABLE_KIND.value)

    def get_action_from_task_kind(self, kind: str, task_kind: str) -> str:
        """
        Return the action of a task kind, as declared by the builder of kind.
        """
        return self._call_builder_method(
            kind,
            BuilderMethodsEnum.GET_ACTION_FROM_TASK_KIND.value,
            task_kind,
        )

    def get_task_kind_from_action(self, kind: str, action: str) -> str:
        """
        Return the task kind of an action, as declared by the builder of kind.
        """
        return self._call_builder_method(
            kind,
            BuilderMethodsEnum.GET_TASK_KIND_FROM_ACTION.value,
            action,
        )

    def get_run_kind_from_action(self, kind: str, action: str) -> str:
        """
        Return the run kind of an action, as declared by the builder of kind.
        """
        return self._call_builder_method(
            kind,
            BuilderMethodsEnum.GET_RUN_KIND_FROM_ACTION.value,
            action,
        )

    @staticmethod
    def _get_kind(**kwargs) -> str:
        """
        Extract the 'kind' from parameters.
        """
        try:
            return kwargs["kind"]
        except KeyError:
            raise BuilderError("Missing 'kind' parameter.")


# Global instance
entity_factory = EntityFactory()
