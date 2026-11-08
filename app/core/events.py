"""Event definitions and event bus for UI and background workers."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List

@dataclass
class StudioEvent:
    event_type: str
    project_id: str = ""
    job_id: str = ""
    output_id: str = ""
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class EventBus:
    """Thread-safe event dispatcher for worker-to-UI communication."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[[StudioEvent], None]]] = {}

    def subscribe(self, event_type: str, callback: Callable[[StudioEvent], None]) -> None:
        self._subscribers.setdefault(event_type, []).append(callback)

    def unsubscribe(self, event_type: str, callback: Callable[[StudioEvent], None]) -> None:
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)

    def publish(self, event: StudioEvent) -> None:
        # Specific subscribers
        for cb in self._subscribers.get(event.event_type, []):
            try:
                cb(event)
            except Exception:
                pass
        # Wildcard subscribers
        for cb in self._subscribers.get("*", []):
            try:
                cb(event)
            except Exception:
                pass

event_bus = EventBus()

