# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import threading
from collections.abc import Sequence
from importlib.metadata import EntryPoint, entry_points
from pkgutil import resolve_name
from typing import TYPE_CHECKING

from digitalhub.utils.exceptions import BuilderError
from digitalhub.utils.logger.logger import get_logger

if TYPE_CHECKING:
    from digitalhub.entities._base.entity.builder import EntityBuilder
    from digitalhub.factory.plugins import CrudPlugin, EntityPlugin
    from digitalhub.runtimes.builder import RuntimeBuilder

logger = get_logger(__name__)


def list_runtime_entry_points() -> list[EntryPoint]:
    """List the entry points of the installed runtimes, sorted by name."""
    return sorted(entry_points(group="digitalhub.runtimes"), key=lambda entry_point: entry_point.name)


def _load_runtime(entry_point: EntryPoint) -> tuple[EntityPlugin, ...]:
    """Load the plugins of a runtime, or none if it cannot be loaded."""
    try:
        return tuple(entry_point.load())
    except Exception as e:
        logger.debug(
            f"Runtime plugin '{entry_point.name}' ({entry_point.value}) cannot be loaded, skipped: {e}",
            exc_info=True,
        )
        return ()


class BuilderRegistry:
    """Builders and shortcuts of the core kinds and of the installed runtimes, registered on first need."""

    def __init__(self) -> None:
        self._entity_builders: dict[str, EntityBuilder] = {}
        self._generic_entity_builders: dict[str, EntityBuilder] = {}
        self._runtime_builders: dict[str, str] = {}
        self._shortcuts: dict[str, CrudPlugin] = {}
        self._core_registered = False
        self._runtimes_registered = False
        self._lock = threading.RLock()

    def get_entity_builder(self, kind: str, entity_type: str | None = None) -> EntityBuilder:
        """Return the builder of a kind, or the generic builder of its type."""
        if kind not in self._entity_builders:
            self._register_core()
        if kind not in self._entity_builders:
            self._register_runtimes()
        if kind in self._entity_builders:
            return self._entity_builders[kind]
        if entity_type is not None and entity_type in self._generic_entity_builders:
            return self._generic_entity_builders[entity_type]
        raise BuilderError(f"Kind '{kind}' not found: is the runtime that provides it installed?")

    def get_runtime_builder(self, kind: str) -> RuntimeBuilder:
        """Return the runtime builder of a kind, imported from its path."""
        if kind not in self._runtime_builders:
            self._register_runtimes()
        if kind not in self._runtime_builders:
            raise BuilderError(
                f"No runtime for kind '{kind}': its runs execute only in Core, "
                "or the runtime that provides it is not installed."
            )
        try:
            return resolve_name(self._runtime_builders[kind])()
        except Exception as e:
            raise BuilderError(f"Runtime builder for kind '{kind}' is not available: {e}") from e

    def get_shortcut(self, name: str) -> CrudPlugin:
        """Return the declaration of a shortcut; shortcuts are attributes, so every failure is an AttributeError."""
        # A dunder probe, such as hasattr(obj, "__wrapped__"), must not start the registration.
        if name.startswith("__"):
            raise AttributeError(f"Shortcut '{name}' not found.")
        try:
            if name not in self._shortcuts:
                self._register_core()
            if name not in self._shortcuts:
                self._register_runtimes()
        except Exception as e:
            raise AttributeError(f"Shortcut '{name}' not available, plugin discovery failed: {e}") from e
        if name not in self._shortcuts:
            raise AttributeError(f"Shortcut '{name}' not found.")
        return self._shortcuts[name]

    def get_shortcut_names(self) -> tuple[str, ...]:
        """Return the names of all the shortcuts, sorted."""
        self._register_runtimes()
        return tuple(sorted(self._shortcuts))

    def _register_core(self) -> None:
        """Register the core kinds and shortcuts, once."""
        with self._lock:
            if self._core_registered:
                return
            from digitalhub.entities.builders import crud_plugins, entity_plugins, generic_entity_builders

            generic_builders = {entity_type: builder() for entity_type, builder in generic_entity_builders.items()}
            self._add(entity_plugins, crud_plugins)
            self._generic_entity_builders = generic_builders
            self._core_registered = True

    def _register_runtimes(self) -> None:
        """Register the kinds and shortcuts of the installed runtimes, after the core ones, once."""
        self._register_core()
        with self._lock:
            if self._runtimes_registered:
                return
            self._add([plugin for entry_point in list_runtime_entry_points() for plugin in _load_runtime(entry_point)])
            self._runtimes_registered = True

    def _add(self, plugins: Sequence[EntityPlugin], shortcuts: Sequence[CrudPlugin] = ()) -> None:
        """Add the kinds and shortcuts of the plugins, all or none."""
        entity_builders = dict(self._entity_builders)
        runtime_builders = dict(self._runtime_builders)
        new_shortcuts = list(shortcuts)
        for plugin in plugins:
            if plugin.kind in entity_builders:
                raise BuilderError(f"Builder {plugin.kind} already exists.")
            entity_builders[plugin.kind] = plugin.builder()
            if plugin.runtime_builder is not None:
                runtime_builders[plugin.kind] = plugin.runtime_builder
            new_shortcuts.extend(plugin.shortcuts)
        all_shortcuts = dict(self._shortcuts)
        for shortcut in new_shortcuts:
            if shortcut.name in all_shortcuts:
                raise BuilderError(f"Shortcut {shortcut.name} already exists.")
            all_shortcuts[shortcut.name] = shortcut
        self._entity_builders = entity_builders
        self._runtime_builders = runtime_builders
        self._shortcuts = all_shortcuts


registry = BuilderRegistry()
