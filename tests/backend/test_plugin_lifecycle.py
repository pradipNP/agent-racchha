"""Unit tests for plugin discovery and lifecycle."""

from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.chrome_plugin import ChromePlugin
from app.core.plugins.plugin_discovery import discover_plugins
from app.core.plugins.plugin_manager import PluginManager


def test_discover_plugins_finds_chrome_plugin() -> None:
    plugins = discover_plugins()

    names = {plugin.name for plugin in plugins}
    assert "ChromePlugin" in names


def test_plugin_manager_auto_discovers_and_initializes() -> None:
    manager = PluginManager(auto_discover=True)

    plugin = manager.get("ChromePlugin")
    assert isinstance(plugin, ChromePlugin)
    assert plugin._initialized is True


def test_plugin_manager_shutdown_calls_plugin_shutdown() -> None:
    manager = PluginManager(auto_discover=True)
    plugin = manager.get("ChromePlugin")

    manager.shutdown_all()
    assert plugin._initialized is False
