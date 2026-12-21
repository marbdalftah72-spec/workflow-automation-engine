"""Workflow definition validation with collected, human-readable errors."""
from __future__ import annotations

import re

from .conditions import validate_condition
from .errors import ValidationError
from .graph import find_cycle

_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def validate_workflow(workflow, registry=None):
    """Return a list of error strings (empty when valid)."""
    errors = []
    if not workflow.name or not str(workflow.name).strip():
        errors.append("workflow name is required")
    if not workflow.steps:
        errors.append("workflow must contain at least one step")
    seen = set()
    for step in workflow.steps:
        if not step.id or not _ID_RE.match(step.id):
            errors.append(f"invalid step id: {step.id!r}")
        if step.id in seen:
            errors.append(f"duplicate step id: {step.id}")
        seen.add(step.id)
        if not step.action:
            errors.append(f"step {step.id}: action is required")
        elif registry is not None and not registry.has(step.action):
            errors.append(f"step {step.id}: unknown action {step.action!r}")
        if step.retries < 0 or step.retries > 10:
            errors.append(f"step {step.id}: retries must be between 0 and 10")
        if step.retry_delay < 0:
            errors.append(f"step {step.id}: retry_delay must be >= 0")
        if step.on_failure not in ("fail", "continue"):
            errors.append(f"step {step.id}: on_failure must be 'fail' or 'continue'")
        if step.id in step.depends_on:
            errors.append(f"step {step.id}: step cannot depend on itself")
        cond_error = validate_condition(step.condition)
        if cond_error:
            errors.append(f"step {step.id}: {cond_error}")
        if step.timeout_seconds is not None and step.timeout_seconds <= 0:
            errors.append(f"step {step.id}: timeout_seconds must be positive")
    for step in workflow.steps:
        for dep in step.depends_on:
            if dep not in seen:
                errors.append(f"step {step.id}: unknown dependency {dep!r}")
    if workflow.steps and not errors:
        cycle = find_cycle(workflow.steps)
        if cycle:
            errors.append("dependency cycle: " + " -> ".join(cycle))
    return errors


def assert_valid(workflow, registry=None):
    errors = validate_workflow(workflow, registry=registry)
    if errors:
        raise ValidationError("invalid workflow: " + "; ".join(errors), errors=errors)
    return workflow


def validate_inputs(workflow, inputs):
    """Inputs must be a JSON-like dict."""
    if inputs is None:
        return []
    if not isinstance(inputs, dict):
        return ["inputs must be an object/dict"]
    return [f"input key must be a string: {k!r}" for k in inputs if not isinstance(k, str)]
