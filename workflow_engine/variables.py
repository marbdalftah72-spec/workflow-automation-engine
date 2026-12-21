"""Template rendering and variable resolution: {{ name }} / {{ a.b.c }}."""
from __future__ import annotations

import re

from .errors import TemplateError

_PATTERN = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\}\}")
_FULL = re.compile(r"^\{\{\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\}\}$")


def resolve(name, context):
    """Resolve a dotted name against nested dicts / objects."""
    current = context
    for part in name.split("."):
        if isinstance(current, dict):
            if part not in current:
                raise TemplateError(f"unknown variable: {name}")
            current = current[part]
        elif hasattr(current, part):
            current = getattr(current, part)
        else:
            raise TemplateError(f"unknown variable: {name}")
    return current


def has_variable(name, context):
    try:
        resolve(name, context)
        return True
    except TemplateError:
        return False


def render_string(text, context, strict=True):
    """Render a string. A lone {{ var }} preserves the native type."""
    match = _FULL.match(text.strip()) if isinstance(text, str) else None
    if match:
        try:
            return resolve(match.group(1), context)
        except TemplateError:
            if strict:
                raise
            return text

    def replace(m):
        try:
            return str(resolve(m.group(1), context))
        except TemplateError:
            if strict:
                raise
            return m.group(0)

    return _PATTERN.sub(replace, text)


def render_value(value, context, strict=True):
    """Recursively render strings inside dicts, lists, and tuples."""
    if isinstance(value, str):
        return render_string(value, context, strict=strict)
    if isinstance(value, dict):
        return {k: render_value(v, context, strict=strict) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [render_value(v, context, strict=strict) for v in value]
    return value


def extract_variables(value):
    """Return the set of variable names referenced by a value."""
    found = set()
    if isinstance(value, str):
        found.update(_PATTERN.findall(value))
    elif isinstance(value, dict):
        for v in value.values():
            found.update(extract_variables(v))
    elif isinstance(value, (list, tuple)):
        for v in value:
            found.update(extract_variables(v))
    return found


class VariableScope:
    """Layered scopes: inputs override workflow variables override defaults."""

    def __init__(self, defaults=None, workflow_vars=None, inputs=None):
        self.layers = [dict(defaults or {}), dict(workflow_vars or {}), dict(inputs or {})]
        self.runtime = {}

    def set(self, name, value):
        self.runtime[name] = value

    def get(self, name, default=None):
        for layer in reversed(self.layers + [self.runtime]):
            if name in layer:
                return layer[name]
        return default

    def as_dict(self):
        merged = {}
        for layer in self.layers:
            merged.update(layer)
        merged.update(self.runtime)
        return merged
