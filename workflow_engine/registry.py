"""Registry of named task handlers available to workflow steps."""
from __future__ import annotations

from .errors import NotFoundError, RegistryError


class TaskRegistry:
    def __init__(self):
        self._handlers = {}
        self._descriptions = {}

    def register(self, name, handler=None, description="", replace=False):
        """Register a handler; usable as a decorator."""
        def decorator(func):
            if name in self._handlers and not replace:
                raise RegistryError(f"handler already registered: {name}")
            self._handlers[name] = func
            self._descriptions[name] = description or (func.__doc__ or "").strip().split("\n")[0]
            return func
        if handler is not None:
            return decorator(handler)
        return decorator

    def get(self, name):
        if name not in self._handlers:
            raise NotFoundError(f"unknown action: {name}")
        return self._handlers[name]

    def has(self, name):
        return name in self._handlers

    def unregister(self, name):
        if name not in self._handlers:
            raise NotFoundError(f"unknown action: {name}")
        del self._handlers[name]
        self._descriptions.pop(name, None)

    def names(self):
        return sorted(self._handlers)

    def describe(self):
        return [{"name": n, "description": self._descriptions.get(n, "")}
                for n in self.names()]

    def __contains__(self, name):
        return name in self._handlers

    def __len__(self):
        return len(self._handlers)
