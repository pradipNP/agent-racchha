"""Automatic discovery of concrete plugin implementations."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from types import ModuleType

from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin

# Infrastructure modules excluded from plugin scanning.
_EXCLUDED_MODULES: frozenset[str] = frozenset(
    {
        "base_plugin",
        "plugin_discovery",
        "plugin_manager",
        "plugin_metadata",
        "plugin_registry",
        "plugin_result",
    }
)


def discover_plugins(package: str = "app.core.plugins") -> list[BasePlugin]:
    """
    Scan a package for concrete BasePlugin subclasses and instantiate them.

    Adding a new plugin file is sufficient — no manual registration required.
    """
    logger = get_logger(__name__)
    package_module = importlib.import_module(package)
    discovered: list[BasePlugin] = []

    if not hasattr(package_module, "__path__"):
        return discovered

    for module_info in pkgutil.iter_modules(package_module.__path__):
        if module_info.name in _EXCLUDED_MODULES:
            continue

        module = importlib.import_module(f"{package}.{module_info.name}")
        discovered.extend(_find_plugin_classes(module, logger))

    logger.info("Discovered %d plugin(s)", len(discovered))
    return discovered


def _find_plugin_classes(module: ModuleType, logger) -> list[BasePlugin]:
    plugins: list[BasePlugin] = []

    for _, candidate in inspect.getmembers(module, inspect.isclass):
        if not _is_concrete_plugin(candidate):
            continue

        plugin = candidate()
        plugins.append(plugin)
        logger.info("Discovered plugin class: %s", candidate.__name__)

    return plugins


def _is_concrete_plugin(candidate: type) -> bool:
    return (
        issubclass(candidate, BasePlugin)
        and candidate is not BasePlugin
        and not inspect.isabstract(candidate)
    )
