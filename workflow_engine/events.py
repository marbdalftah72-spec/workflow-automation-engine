"""A tiny synchronous event bus for run/step lifecycle events."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class Event:
    type: str
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class EventBus:
    def __init__(self, keep_history=True):
        self._subscribers = {}
        self.history = []
        self.keep_history = keep_history

    def subscribe(self, event_type, handler):
        self._subscribers.setdefault(event_type, []).append(handler)
        return handler

    def unsubscribe(self, event_type, handler):
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)
            return True
        return False

    def publish(self, event_type, payload=None):
        event = Event(type=event_type, payload=dict(payload or {}))
        if self.keep_history:
            self.history.append(event)
        delivered = 0
        for handler in list(self._subscribers.get(event_type, [])):
            handler(event)
            delivered += 1
        for handler in list(self._subscribers.get("*", [])):
            handler(event)
            delivered += 1
        return delivered

    def events_of(self, event_type):
        return [e for e in self.history if e.type == event_type]

    def clear(self):
        self.history.clear()
