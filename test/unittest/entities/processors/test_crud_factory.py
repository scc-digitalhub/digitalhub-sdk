# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import pytest

from digitalhub.entities._processors import crud_factory
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.entities._processors.crud_factory import MaterialEntityCRUD
from digitalhub.entities.dataitem._base.entity import Dataitem


@pytest.fixture
def create_entity(monkeypatch) -> Mock:
    entity = Mock(spec=Dataitem)
    create_entity = Mock(return_value=entity)
    monkeypatch.setattr(crud_factory, "eval_local_source", Mock())
    monkeypatch.setattr(ContextEntityMaterialProcessor, "create_material_entity", create_entity)
    monkeypatch.setattr(ContextEntityMaterialProcessor, "upload_material", Mock(return_value=entity))
    return create_entity


def test_log_keeps_an_explicit_path(monkeypatch, create_entity) -> None:
    get_default_store = Mock()
    monkeypatch.setattr(crud_factory, "get_default_store", get_default_store)

    MaterialEntityCRUD(Dataitem).log(
        project="project",
        kind="dataitem",
        source="./data.csv",
        name="data",
        path="s3://bucket/existing.csv",
        format="csv",
    )

    assert create_entity.call_args.kwargs["path"] == "s3://bucket/existing.csv"
    assert "uuid" not in create_entity.call_args.kwargs
    get_default_store.assert_not_called()


def test_log_generates_the_path_in_the_default_store(monkeypatch, create_entity) -> None:
    get_default_store = Mock(return_value="s3://bucket")
    build_path = Mock(return_value="s3://bucket/project/dataitem/data/id/data.csv")
    monkeypatch.setattr(crud_factory, "get_default_store", get_default_store)
    monkeypatch.setattr(crud_factory, "build_uuid", Mock(return_value="id"))
    monkeypatch.setattr(crud_factory, "build_log_path_from_source", build_path)

    MaterialEntityCRUD(Dataitem).log(project="project", kind="dataitem", source="./data.csv", name="data")

    assert create_entity.call_args.kwargs["uuid"] == "id"
    assert create_entity.call_args.kwargs["path"] == "s3://bucket/project/dataitem/data/id/data.csv"
    get_default_store.assert_called_once_with("project")
    build_path.assert_called_once_with(
        "project",
        "dataitem",
        "data",
        "id",
        "./data.csv",
        default_store="s3://bucket",
    )


def test_log_names_the_path_with_the_given_uuid(monkeypatch, create_entity) -> None:
    build_path = Mock(return_value="s3://bucket/project/dataitem/data/given-id/data.csv")
    monkeypatch.setattr(crud_factory, "get_default_store", Mock(return_value="s3://bucket"))
    monkeypatch.setattr(crud_factory, "build_log_path_from_source", build_path)

    MaterialEntityCRUD(Dataitem).log(
        project="project", kind="dataitem", source="./data.csv", name="data", uuid="given-id"
    )

    assert create_entity.call_args.kwargs["uuid"] == "given-id"
    assert build_path.call_args.args[3] == "given-id"
