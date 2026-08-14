"""Local Windows browser automation for Racchha computer-control tasks."""

from app.core.automation.browser_controller import BrowserController
from app.core.automation.chrome_discovery import discover_chrome_executable

__all__ = ["BrowserController", "discover_chrome_executable"]
