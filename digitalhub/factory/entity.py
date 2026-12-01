# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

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

    def build_entity_from_params(self, entity_type: str | None = None, **kwargs) -> ContextEntity:
        """
        Build an entity from parameters.
        """
        builder = registry.get_entity_builder(_get_kind(kwargs), entity_type=entity_type)
        return builder.build(**kwargs)

    def build_entity_from_dict(self, obj: dict, entity_type: str | None = None) -> ContextEntity:
        """
        Build an entity from a dictionary.
        """
        builder = registry.get_entity_builder(_get_kind(obj), entity_type=entity_type)
        return builder.from_dict(obj)

    def build_spec(self, kind_to_build_from: str, **kwargs) -> Spec:
        """
        Build an entity spec.
        """
        return registry.get_entity_builder(kind_to_build_from).build_spec(**kwargs)

    def build_status(self, kind_to_build_from: str, **kwargs) -> Status:
        """
        Build an entity status.
        """
        return registry.get_entity_builder(kind_to_build_from).build_status(**kwargs)

    def get_entity_type_from_kind(self, kind: str) -> str:
        """
        Return the entity type of a kind.
        """
        return registry.get_entity_builder(kind).get_entity_type()

    def get_executable_kind(self, kind: str) -> str:
        """
        Return the kind of the executable that a kind belongs to.
        """
        return registry.get_entity_builder(kind).get_executable_kind()  # ty: ignore[missing-attribute]

    def get_action_from_task_kind(self, kind: str, task_kind: str) -> str:
        """
        Return the action of a task kind, as declared by the builder of kind.
        """
        return registry.get_entity_builder(kind).get_action_from_task_kind(task_kind)  # ty: ignore[missing-attribute]

    def get_task_kind_from_action(self, kind: str, action: str) -> str:
        """
        Return the task kind of an action, as declared by the builder of kind.
        """
        return registry.get_entity_builder(kind).get_task_kind_from_action(action)  # ty: ignore[missing-attribute]

    def get_run_kind_from_action(self, kind: str, action: str) -> str:
        """
        Return the run kind of an action, as declared by the builder of kind.
        """
        return registry.get_entity_builder(kind).get_run_kind_from_action(action)  # ty: ignore[missing-attribute]


def _get_kind(params: dict) -> str:
    """
    Return the kind in the parameters, or raise BuilderError.
    """
    try:
        return params["kind"]
    except KeyError:
        raise BuilderError("Missing 'kind' parameter.")


# Global instance
entity_factory = EntityFactory()
