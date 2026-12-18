# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from digitalhub.entities._commons.utils import build_log_name_from_source, build_name_from_uri, ensure_instance
from digitalhub.stores.data.api import get_store
from digitalhub.utils.logger.logger import get_logger
from digitalhub.utils.uri_utils import parse_sql_path

logger = get_logger(__name__)


def kind_warning(
    requested_kind: str | None,
    set_kind: str,
    entity_type: str,
) -> None:
    """
    Raise ValueError if a kind is requested and differs from the set one; warn that a matching one is ignored.
    """
    if requested_kind is not None:
        if requested_kind != set_kind:
            raise ValueError(
                f"Detected 'kind' in kwargs: kind='{requested_kind}'. This method is intended for logging {entity_type} of kind '{set_kind}'. Try to use the method '<log/register>_{requested_kind}' (if it exists)."
            )
        logger.warning("Detected 'kind' in kwargs. The kind parameter is not necessary and will be ignored.")


def name_warning(inferred_name: str, entity_kind: str) -> None:
    """
    Log a warning when an entity name is inferred from its source.
    """
    logger.warning(f"Name not provided for '{entity_kind}'. Inferred name: '{inferred_name}'.")


def build_register_name(name: str | None, source: str, entity_kind: str, declared_scheme: bool = False) -> str:
    """
    Return the name, or build it from the source and warn about the inferred name.

    A source whose scheme the kind declares is not interpreted: the name comes from its path or host.
    """
    if name is not None:
        return name
    name = build_name_from_uri(source) if declared_scheme else build_log_name_from_source(source)
    name_warning(inferred_name=name, entity_kind=entity_kind)
    return name


def build_sql_path(project: str, path: str) -> str:
    """
    Complete ``sql://<table>`` to ``sql://<database>/<project>/<table>``; a full path is checked and kept.

    The database is the one of the SQL credentials, and each project has its own schema.
    """
    from digitalhub.stores.data.sql.store import SqlStore

    scheme, table = path.split("://", 1)
    if "/" in table:
        parse_sql_path(path)
        return path
    database = ensure_instance(get_store(path, project), SqlStore).database
    return f"{scheme}://{database}/{project}/{table}"
