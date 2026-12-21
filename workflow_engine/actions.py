"""Built-in task handlers. Signature: handler(params, context) -> output."""
from __future__ import annotations

import hashlib
import json
import time

from .errors import ExecutionError
from .registry import TaskRegistry


def echo(params, context):
    """Return params.value (or the whole params dict)."""
    return params.get("value", dict(params))


def noop(params, context):
    """Do nothing and return None."""
    return None


def log(params, context):
    """Collect a log message as the step output."""
    return {"level": params.get("level", "info"), "message": str(params.get("message", ""))}


def set_variable(params, context):
    """Set a context variable; returns the value."""
    name = params.get("name")
    if not name:
        raise ExecutionError("set_variable requires params.name")
    context[name] = params.get("value")
    return params.get("value")


def upper(params, context):
    """Upper-case params.value."""
    return str(params.get("value", "")).upper()


def lower(params, context):
    """Lower-case params.value."""
    return str(params.get("value", "")).lower()


def concat(params, context):
    """Join params.parts with params.separator."""
    sep = str(params.get("separator", ""))
    return sep.join(str(p) for p in params.get("parts", []))


def add(params, context):
    """Sum params.values (numbers)."""
    return sum(params.get("values", []))


def multiply(params, context):
    """Multiply params.values."""
    result = 1
    for value in params.get("values", []):
        result *= value
    return result


def count(params, context):
    """Count items in params.value."""
    value = params.get("value", [])
    return len(value)


def filter_list(params, context):
    """Keep items equal to params.equals, or truthy items if omitted."""
    items = params.get("value", [])
    if "equals" in params:
        return [i for i in items if i == params["equals"]]
    return [i for i in items if i]


def map_field(params, context):
    """Extract params.field from each dict in params.value."""
    field = params.get("field")
    return [item.get(field) if isinstance(item, dict) else None
            for item in params.get("value", [])]


def sort_list(params, context):
    """Sort params.value; params.reverse for descending."""
    return sorted(params.get("value", []), reverse=bool(params.get("reverse", False)))


def delay(params, context):
    """Sleep briefly (capped at 5 seconds); returns seconds slept."""
    seconds = min(float(params.get("seconds", 0)), 5.0)
    if seconds > 0:
        time.sleep(seconds)
    return seconds


def fail(params, context):
    """Always fail with params.message (useful for retry/failure paths)."""
    raise ExecutionError(str(params.get("message", "step failed on purpose")))


def flaky(params, context):
    """Fail the first params.fail_times attempts, then succeed.

    Attempt counting uses a counter stored on the context, keyed by
    params.key (default "flaky"), so retries make progress.
    """
    key = f"_flaky_{params.get('key', 'default')}"
    context[key] = context.get(key, 0) + 1
    if context[key] <= int(params.get("fail_times", 1)):
        raise ExecutionError(f"flaky failure {context[key]}")
    return {"attempts": context[key], "value": params.get("value")}


def assert_equal(params, context):
    """Fail unless params.actual == params.expected."""
    if params.get("actual") != params.get("expected"):
        raise ExecutionError(
            f"assert_equal failed: {params.get('actual')!r} != {params.get('expected')!r}")
    return True


def json_parse(params, context):
    """Parse params.value (a JSON string) into data."""
    try:
        return json.loads(params.get("value", "null"))
    except (ValueError, TypeError) as exc:
        raise ExecutionError(f"invalid JSON: {exc}") from exc


def json_stringify(params, context):
    """Serialize params.value to a JSON string."""
    return json.dumps(params.get("value"), sort_keys=True, default=str)


def hash_value(params, context):
    """SHA-256 hex digest of params.value."""
    return hashlib.sha256(str(params.get("value", "")).encode("utf-8")).hexdigest()


def merge_dicts(params, context):
    """Merge params.dicts left-to-right into one dict."""
    merged = {}
    for item in params.get("dicts", []):
        if isinstance(item, dict):
            merged.update(item)
    return merged


def default_registry():
    registry = TaskRegistry()
    for name, func in [
        ("echo", echo), ("noop", noop), ("log", log),
        ("set_variable", set_variable), ("upper", upper), ("lower", lower),
        ("concat", concat), ("add", add), ("multiply", multiply),
        ("count", count), ("filter_list", filter_list),
        ("map_field", map_field), ("sort_list", sort_list),
        ("delay", delay), ("fail", fail), ("flaky", flaky),
        ("assert_equal", assert_equal), ("json_parse", json_parse),
        ("json_stringify", json_stringify), ("hash_value", hash_value),
        ("merge_dicts", merge_dicts),
    ]:
        registry.register(name, func)
    return registry
