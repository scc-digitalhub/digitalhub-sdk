# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._processors.crud_factory import ExecutableEntityCRUD
from digitalhub.entities.function._base.entity import Function

_crud = ExecutableEntityCRUD(Function)


def new_function(
    project: str,
    name: str,
    kind: str,
    uuid: str | None = None,
    version: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
    embedded: bool = False,
    extensions: list[dict] | None = None,
    **kwargs,
) -> Function:
    """
    Create a new function entity in the backend.

    Parameters
    ----------
    project : str
        Project name.
    name : str
        Entity name.
    kind : str
        Entity kind.
    uuid : str, optional
        Entity identifier.
    version : str, optional
        Entity version.
    description : str, optional
        Human-readable entity description.
    labels : list[str], optional
        Entity labels.
    embedded : bool, default=False
        Whether to embed the entity specification in the project specification.
    extensions : list[dict], optional
        Extensions that Core creates with the entity, as ``{name, kind, **spec}``:
        the name is optional and every other field goes in the spec.
    **kwargs : dict
        Additional entity specification parameters.

    Returns
    -------
    Function
        Created function entity.

    Examples
    --------
    Create a Python function:

    ```python
    import digitalhub as dh

    function = dh.new_function(
        project="my-project",
        name="my-function",
        kind="python",
        code_src="function.py",
        handler="function-handler",
    )
    ```
    """
    return _crud.create(
        project=project,
        name=name,
        kind=kind,
        uuid=uuid,
        version=version,
        description=description,
        labels=labels,
        embedded=embedded,
        extensions=extensions,
        **kwargs,
    )


def get_function(
    identifier: str,
    project: str | None = None,
    entity_id: str | None = None,
) -> Function:
    """
    Get a function entity from the backend.

    Parameters
    ----------
    identifier : str
        Entity name or entity key (``store://<project>/<entity_type>/<kind>/<(name>:)<uuid>``).
    project : str, optional
        Project name. Required when ``identifier`` is an entity name.
    entity_id : str, optional
        Entity identifier. If omitted, the latest version is returned.

    Returns
    -------
    Function
        Retrieved function entity.

    Examples
    --------
    Get the latest function by name and project:

    ```python
    import digitalhub as dh

    function = dh.get_function("my-function", project="my-project")
    ```

    Get a specific function version by key:

    ```python
    function = dh.get_function(
        "store://my-project/function/python/my-function:123e4567-e89b-42d3-a456-426614174000",
    )
    ```
    """
    return _crud.get(identifier, project, entity_id)


def get_function_versions(
    identifier: str,
    project: str | None = None,
) -> list[Function]:
    """
    Get all versions of a function entity from the backend.

    Parameters
    ----------
    identifier : str
        Entity name or entity key (``store://<project>/<entity_type>/<kind>/<(name>:)<uuid>``).
    project : str, optional
        Project name. Required when ``identifier`` is an entity name.

    Returns
    -------
    list[Function]
        All versions of the function entity.

    Examples
    --------
    Get all function versions by name and project:

    ```python
    import digitalhub as dh

    functions = dh.get_function_versions("my-function", project="my-project")
    ```

    Get all function versions by key:

    ```python
    functions = dh.get_function_versions(
        "store://my-project/function/python/my-function:123e4567-e89b-42d3-a456-426614174000",
    )
    ```
    """
    return _crud.get_versions(identifier, project)


def list_functions(
    project: str,
    q: str | None = None,
    name: str | None = None,
    kind: str | None = None,
    labels: list[str] | None = None,
    user: str | None = None,
    state: str | None = None,
    created: str | None = None,
    updated: str | None = None,
    versions: str | None = None,
) -> list[Function]:
    """
    List function entities in a project.

    Parameters
    ----------
    project : str
        Project name.
    q : str, optional
        Query string used to filter entities.
    name : str, optional
        Entity name used to filter results.
    kind : str, optional
        Entity kind used to filter results.
    labels : list[str], optional
        Labels used to filter results.
    user : str, optional
        User who created the entity.
    state : str, optional
        Entity state used to filter results.
    created : str, optional
        Creation date filter.
    updated : str, optional
        Update date filter.
    versions : str, optional
        Version filter. Defaults to the latest version.

    Returns
    -------
    list[Function]
        Function entities matching the filters.

    Examples
    --------
    List functions in a project:

    ```python
    import digitalhub as dh

    functions = dh.list_functions(project="my-project")
    ```
    """
    return _crud.list(
        project,
        q=q,
        name=name,
        kind=kind,
        labels=labels,
        user=user,
        state=state,
        created=created,
        updated=updated,
        versions=versions,
    )


def import_function(
    file: str | None = None,
    key: str | None = None,
    reset_id: bool = False,
    context: str | None = None,
) -> Function:
    """
    Import a function entity from a YAML file or entity key.

    Parameters
    ----------
    file : str, optional
        Path to a YAML file containing the entity descriptor. Provide either
        ``file`` or ``key``.
    key : str, optional
        Entity key (``store://<project>/<entity_type>/<kind>/<(name>:)<uuid>``). Provide
        either ``file`` or ``key``.
    reset_id : bool, default=False
        Whether to generate a new entity identifier instead of preserving the
        identifier from the imported entity.
    context : str, optional
        Project name used for context resolution. If omitted, the project from
        the entity descriptor is used.

    Returns
    -------
    Function
        Imported function entity.

    Examples
    --------
    Import a function from a YAML file:

    ```python
    import digitalhub as dh

    function = dh.import_function("my-function.yaml")
    ```
    """
    return _crud.import_entity(file, key, reset_id, context)


def load_function(file: str, context: str | None = None) -> Function:
    """
    Load a function entity from a YAML file.

    Parameters
    ----------
    file : str
        Path to a YAML file containing the entity descriptor.
    context : str, optional
        Project name used for context resolution. If omitted, the project from
        the entity descriptor is used.

    Returns
    -------
    Function
        Loaded function entity. An existing entity is updated when it can be
        identified; otherwise, a new entity is created.
    """
    return _crud.load(file, context)


def update_function(entity: Function) -> Function:
    """
    Update a function entity in the backend.

    Parameters
    ----------
    entity : Function
        Entity to update. The entity specification is immutable.

    Returns
    -------
    Function
        Updated function entity.

    Examples
    --------
    Update a function description:

    ```python
    import digitalhub as dh

    function = dh.get_function("my-function", project="my-project")
    function.set_description("Updated function")
    function = dh.update_function(function)
    ```
    """
    return _crud.update(entity)


def delete_function(
    identifier: str,
    project: str | None = None,
    entity_id: str | None = None,
    delete_all_versions: bool = False,
    cascade: bool = True,
) -> dict:
    """
    Delete one or more versions of a function entity from the backend.

    Parameters
    ----------
    identifier : str
        Entity name or entity key (``store://<project>/<entity_type>/<kind>/<(name>:)<uuid>``). Use an entity name
        when ``delete_all_versions`` is True.
    project : str, optional
        Project name. Required when ``identifier`` is an entity name.
    entity_id : str, optional
        Identifier of the version to delete. Required when
        ``delete_all_versions`` is False and ``identifier`` does not contain
        the version identifier.
    delete_all_versions : bool, default=False
        Whether to delete all versions of the named entity. When False, only
        one version is deleted.
    cascade : bool, default=True
        Whether to request cascade deletion from the backend.

    Returns
    -------
    dict
        Response data from the backend.

    Examples
    --------
    Delete one function version by key:

    ```python
    import digitalhub as dh

    dh.delete_function(
        "store://my-project/function/python/my-function:123e4567-e89b-42d3-a456-426614174000",
    )
    ```

    Delete one function version by name and project:

    ```python
    dh.delete_function(
        "my-function",
        project="my-project",
        entity_id="123e4567-e89b-42d3-a456-426614174000",
    )
    ```

    Delete all function versions by name and project:

    ```python
    dh.delete_function(
        "my-function",
        project="my-project",
        delete_all_versions=True,
    )
    ```
    """
    return _crud.delete(
        identifier,
        project,
        entity_id,
        delete_all_versions=delete_all_versions,
        cascade=cascade,
    )
