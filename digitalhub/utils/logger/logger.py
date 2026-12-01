# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import logging
import os

_ROOT_LOGGER_NAME = "dhcore"
_ENV_LOG_LEVEL = "DHCORE_LOG_LEVEL"
_ENV_LOG_FORMAT = "DHCORE_LOG_FORMAT"
_DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
_root_logger = logging.getLogger(_ROOT_LOGGER_NAME)
if not any(isinstance(handler, logging.NullHandler) for handler in _root_logger.handlers):
    _root_logger.addHandler(logging.NullHandler())


class _ConfiguredStreamHandler(logging.StreamHandler):
    pass


def _resolve_level(level: int | str) -> int:
    if isinstance(level, int):
        return level
    if not isinstance(level, str):
        raise TypeError("Logging level must be an integer or string.")
    resolved_level = getattr(logging, level.upper(), None)
    if isinstance(resolved_level, int):
        return resolved_level
    raise ValueError(f"Unknown logging level: {level!r}")


def configure_logging(level: int | str = logging.INFO) -> None:
    """Configure formatted console logging for the dhcore logger."""
    resolved_level = _resolve_level(level)
    handler = next(
        (handler for handler in _root_logger.handlers if isinstance(handler, _ConfiguredStreamHandler)),
        None,
    )
    if handler is None:
        handler = _ConfiguredStreamHandler()
        _root_logger.addHandler(handler)

    log_format = os.environ.get(_ENV_LOG_FORMAT, _DEFAULT_FORMAT)
    handler.setFormatter(logging.Formatter(log_format))
    handler.setLevel(resolved_level)
    _root_logger.setLevel(resolved_level)
    _root_logger.propagate = False


def get_logger(name: str | None = None) -> logging.Logger:
    """
    Return the dhcore logger, or its child called name; a name already under dhcore is used as is.
    """
    if name is None:
        return _root_logger
    if name == _ROOT_LOGGER_NAME or name.startswith(_ROOT_LOGGER_NAME + "."):
        return logging.getLogger(name)
    return _root_logger.getChild(name)


_environment_level = os.environ.get(_ENV_LOG_LEVEL)
if _environment_level is not None:
    configure_logging(_environment_level)
