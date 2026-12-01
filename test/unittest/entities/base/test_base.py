# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import json

from digitalhub.entities._base.entity.entity import BaseEntity
from digitalhub.entities._base.entity.spec import Spec
from digitalhub.entities._base.entity.status import Status
from digitalhub.entities._base.metadata.entity import Metadata


def _entity() -> BaseEntity:
    entity = BaseEntity("kind", Metadata(name="name"), Spec(), Status())
    entity.key = "key"
    return entity


def test_to_dict_keeps_listed_fields_without_none_values_and_empty_sections() -> None:
    entity = _entity()
    entity.not_listed = "value"

    assert entity.to_dict() == {"kind": "kind", "metadata": {"name": "name"}, "key": "key"}


def test_to_dict_appends_unknown_fields_read_from_the_backend() -> None:
    entity = _entity()
    entity._extra = {"future_field": 1}

    assert entity.to_dict() == {"kind": "kind", "metadata": {"name": "name"}, "key": "key", "future_field": 1}


def test_to_json_serializes_to_dict() -> None:
    assert json.loads(_entity().to_json()) == _entity().to_dict()


def test_repr_returns_dictionary_representation() -> None:
    assert repr(_entity()) == str(_entity().to_dict())
