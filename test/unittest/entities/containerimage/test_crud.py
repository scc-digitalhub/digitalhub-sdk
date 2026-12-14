# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

import digitalhub.entities.containerimage.crud as containerimage_crud
from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities.containerimage._base.entity import Containerimage


def test_new_containerimage_delegates_to_context_processor(monkeypatch) -> None:
    entity = Mock(spec=Containerimage)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "create_context_entity_from_params", create_entity)

    result = containerimage_crud.new_containerimage(
        project="my-project",
        name="api",
        kind="container-image",
        uuid="image-id",
        version="1.2.3",
        description="API image",
        labels=["production"],
        embedded=True,
        image="registry.example.com/api:1.2.3",
        architecture="amd64",
    )

    assert result is entity
    create_entity.assert_called_once_with(
        project="my-project",
        name="api",
        kind="container-image",
        uuid="image-id",
        version="1.2.3",
        description="API image",
        labels=["production"],
        embedded=True,
        extensions=None,
        entity_type=EntityTypes.CONTAINERIMAGE.value,
        image="registry.example.com/api:1.2.3",
        architecture="amd64",
    )


@pytest.mark.parametrize(
    ("function_name", "processor_name", "kwargs", "expected_kwargs"),
    [
        (
            "get_containerimage",
            "read_context_entity",
            {"identifier": "image-key", "project": "my-project", "entity_id": "image-id"},
            {
                "identifier": "image-key",
                "entity_type": EntityTypes.CONTAINERIMAGE.value,
                "project": "my-project",
                "entity_id": "image-id",
            },
        ),
        (
            "get_containerimage_versions",
            "read_context_entity_versions",
            {"identifier": "api", "project": "my-project"},
            {"identifier": "api", "entity_type": EntityTypes.CONTAINERIMAGE.value, "project": "my-project"},
        ),
        (
            "list_containerimages",
            "list_context_entities",
            {
                "project": "my-project",
                "q": "query",
                "name": "api",
                "kind": "container-image",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
            {
                "project": "my-project",
                "entity_type": EntityTypes.CONTAINERIMAGE.value,
                "q": "query",
                "name": "api",
                "kind": "container-image",
                "labels": ["production", "validated"],
                "user": "user",
                "state": "READY",
                "created": "created",
                "updated": "updated",
                "versions": "all",
            },
        ),
        (
            "import_containerimage",
            "import_context_entity",
            {"file": "image.yaml", "key": "image-key", "reset_id": True, "context": "project"},
            None,
        ),
        ("load_containerimage", "load_context_entity", {"file": "image.yaml", "context": "my-project"}, None),
        (
            "delete_containerimage",
            "delete_context_entity",
            {
                "identifier": "api",
                "project": "my-project",
                "entity_id": "image-id",
                "delete_all_versions": True,
                "cascade": False,
            },
            {
                "identifier": "api",
                "entity_type": EntityTypes.CONTAINERIMAGE.value,
                "project": "my-project",
                "entity_id": "image-id",
                "delete_all_versions": True,
                "cascade": False,
            },
        ),
    ],
)
def test_containerimage_operations_delegate_to_processor(
    function_name: str,
    processor_name: str,
    kwargs: dict,
    expected_kwargs: dict | None,
    monkeypatch,
) -> None:
    entity = Mock(spec=Containerimage)
    returned = [entity] if processor_name in ("list_context_entities", "read_context_entity_versions") else entity
    processor = Mock(return_value=returned)
    monkeypatch.setattr(ContextEntityCRUDProcessor, processor_name, processor)

    result = getattr(containerimage_crud, function_name)(**kwargs)

    assert result == returned
    if function_name == "import_containerimage":
        processor.assert_called_once_with(
            kwargs["file"],
            kwargs["key"],
            kwargs["reset_id"],
            kwargs["context"],
        )
    elif function_name == "load_containerimage":
        processor.assert_called_once_with(kwargs["file"], kwargs["context"])
    else:
        processor.assert_called_once_with(**expected_kwargs)


def test_update_containerimage_updates_the_passed_entity(monkeypatch) -> None:
    entity = Mock()
    update_entity = Mock(return_value=entity)
    monkeypatch.setattr(ContextEntityCRUDProcessor, "update_context_entity", update_entity)

    assert containerimage_crud.update_containerimage(entity) is entity
    update_entity.assert_called_once_with(entity)
