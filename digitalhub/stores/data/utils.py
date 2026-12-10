# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing

from digitalhub.stores.data.api import get_store
from digitalhub.utils.exceptions import StoreError

if typing.TYPE_CHECKING:
    from digitalhub.entities._mixin.material.protocol import MaterialProtocol
    from digitalhub.stores.data._base.store import Store
    from digitalhub.stores.data.s3.store import BaseClient
    from digitalhub.stores.data.sql.store import Engine


def get_store_by_entity(entity: MaterialProtocol) -> Store:
    """
    Get the store associated with the given entity
    (Artifact, Dataitem or Model).

    Parameters
    ----------
    entity : MaterialProtocol
        The entity for which to get the store.

    Returns
    -------
    Store
        The store associated with the given entity.
    """
    return get_store(entity.spec.path, entity.project)


def get_s3_client() -> BaseClient:
    """
    Returns a boto3 S3 client.

    Returns
    -------
    BaseClient
        A boto3 S3 client instance.
    """
    from digitalhub.stores.data.s3.store import S3Store

    store = get_store("s3://")
    if not isinstance(store, S3Store):
        raise StoreError(f"Expected an S3 store, got {type(store).__name__}.")
    return store.get_s3_client()


def get_sql_engine(schema: str | None = None) -> Engine:
    """
    Returns a SQLAlchemy engine connected to the database.

    Parameters
    ----------
    schema : str, optional
        The schema to connect to.

    Returns
    -------
    Engine
        A SQLAlchemy engine instance connected to the database.
    """
    from digitalhub.stores.data.sql.store import SqlStore

    store = get_store("sql://")
    if not isinstance(store, SqlStore):
        raise StoreError(f"Expected a SQL store, got {type(store).__name__}.")
    return store.get_engine(schema=schema)
