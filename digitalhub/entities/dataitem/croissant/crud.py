# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
from pathlib import Path

from digitalhub.context.api import get_default_store
from digitalhub.entities._commons.enums import EntityKinds, EntityTypes
from digitalhub.entities._commons.utils import ensure_instance
from digitalhub.entities.dataitem._base.crud import log_base_dataitem, register_base_dataitem
from digitalhub.entities.dataitem.croissant.entity import DataitemCroissant
from digitalhub.entities.dataitem.croissant.utils import (
    METADATA_DEFAULT_NAME,
    build_croissant_kwargs,
    get_croissant_dataset,
    get_files_from_croissant,
    get_metadata_fields_from_croissant,
    validate_croissant_source,
)
from digitalhub.utils.exceptions import EntityErrorFileNotFound
from digitalhub.utils.types import SourcesOrListOfSources


def log_croissant(
    project: str,
    name: str,
    source: str,
    drop_existing: bool = False,
    path: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
    version: str | None = None,
    **kwargs,
) -> DataitemCroissant:
    """
    Create and upload a Croissant dataitem entity.

    Parameters
    ----------
    project : str
        Project name.
    name : str
        Entity name.
    source : str
        Croissant metadata JSON file path.
    drop_existing : bool, default=False
        Whether to drop existing entity with the same name.
    path : str, optional
        Destination path. If omitted, it is generated.
    description : str, optional
        Human-readable entity description.
    labels : list[str], optional
        Entity labels.
    version : str, optional
        Entity version.
    **kwargs : dict
        Additional dataitem specification parameters.

    Returns
    -------
    DataitemCroissant
        Created Croissant dataitem entity with uploaded files.

    Examples
    --------
    Log a Croissant dataset from its metadata file:

    ```python
    import digitalhub as dh

    dataitem = dh.log_croissant(
        project="my-project",
        name="catalog",
        source="./data/croissant/metadata.json",
        description="Product catalog described with Croissant metadata.",
    )
    ```
    """
    # Validate the source and transform it to point to the
    # metadata.json file if it's a directory
    metadata_file = validate_croissant_source(source)
    metadata_folder = Path(metadata_file).parent.resolve()

    kwargs = build_croissant_kwargs(
        project=project,
        entity_type=EntityTypes.DATAITEM.value,
        name=name,
        path=path,
        default_store=lambda: get_default_store(project),
        **kwargs,
    )

    # Get the dataset and files from the Croissant metadata
    dataset = get_croissant_dataset(metadata_file)
    files = get_files_from_croissant(dataset, metadata_file)

    # Change working dir to the metadata.json parent to
    # correctly resolve relative paths in content_url
    current_dir = os.getcwd()
    os.chdir(metadata_folder)
    sources = files + [METADATA_DEFAULT_NAME]

    # Log dataitem in the context of the metadata.json dir
    try:
        dataitem = log_base_dataitem(
            project=project,
            name=name,
            kind=EntityKinds.DATAITEM_CROISSANT.value,
            source=sources,
            drop_existing=drop_existing,
            description=description,
            labels=labels,
            version=version,
            **kwargs,
        )
    except EntityErrorFileNotFound as e:
        raise EntityErrorFileNotFound(
            f"One or more files specified in the Croissant {METADATA_DEFAULT_NAME} were not found. "
            f"Please verify that all content URLs in the {METADATA_DEFAULT_NAME} are correct and that the corresponding files are present."
        ) from e
    finally:
        os.chdir(current_dir)

    # Update metadata fields from Croissant
    metadata = get_metadata_fields_from_croissant(dataset)
    dataitem.metadata.name = metadata[0]
    dataitem.metadata.description = metadata[1]
    if metadata[2] is not None:
        dataitem.metadata.labels = metadata[2]
    dataitem.update()

    return ensure_instance(dataitem, DataitemCroissant)


def register_croissant(
    project: str,
    source: SourcesOrListOfSources,
    name: str | None = None,
    uuid: str | None = None,
    version: str | None = None,
    description: str | None = None,
    labels: list[str] | None = None,
    embedded: bool = False,
    extensions: list[dict] | None = None,
    **kwargs,
) -> DataitemCroissant:
    """
    Register a Croissant dataitem entity for an existing source.

    Parameters
    ----------
    project : str
        Project name.
    source : SourcesOrListOfSources
        Path or URI of the existing Croissant dataitem.
    name : str, optional
        Entity name. If omitted, it is inferred from ``source``.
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
        Additional dataitem specification parameters.

    Returns
    -------
    DataitemCroissant
        Registered Croissant dataitem entity.

    Examples
    --------
    Register a Croissant dataset that already exists in remote storage:

    ```python
    import digitalhub as dh

    dataitem = dh.register_croissant(
        project="my-project",
        name="registered-catalog",
        source="s3://my-bucket/data/croissant/metadata.json",
    )
    ```
    """
    dataitem = register_base_dataitem(
        project=project,
        source=source,
        entity_kind=EntityKinds.DATAITEM_CROISSANT.value,
        name=name,
        uuid=uuid,
        version=version,
        description=description,
        labels=labels,
        embedded=embedded,
        extensions=extensions,
        **kwargs,
    )
    return ensure_instance(dataitem, DataitemCroissant)
