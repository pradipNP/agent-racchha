"""In-process publish/subscribe event bus for decoupled core components."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any, TypeVar

from app.core.logger.logger import get_logger

EventPayload = TypeVar("EventPayload")
EventHandler = Callable[[EventPayload], None]


class EventBus:
    """Simple synchronous event bus for core-layer observability."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler[Any]]] = defaultdict(list)
        self._logger = get_logger(__name__)

    def subscribe(self, event_name: str, handler: EventHandler[Any]) -> None:
        self._subscribers[event_name].append(handler)

    def publish(self, event_name: str, payload: Any) -> None:
        self._logger.debug("Publishing event '%s'", event_name)

        for handler in self._subscribers[event_name]:
            handler(payload)
