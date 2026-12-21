"""JSON serialization for workflows and run records."""
from __future__ import annotations

import json

from .errors import ValidationError
from .models import RunRecord, RunStatus, Step, StepResult, StepStatus, Workflow


def step_to_dict(step):
    return {
        "id": step.id, "name": step.name, "action": step.action,
        "params": step.params, "depends_on": list(step.depends_on),
        "retries": step.retries, "retry_delay": step.retry_delay,
        "condition": step.condition, "on_failure": step.on_failure,
        "timeout_seconds": step.timeout_seconds,
    }


def step_from_dict(data):
    if not isinstance(data, dict) or "id" not in data or "action" not in data:
        raise ValidationError(f"step requires id and action: {data!r}")
    return Step(
        id=data["id"], action=data["action"], name=data.get("name", ""),
        params=data.get("params") or {}, depends_on=data.get("depends_on") or [],
        retries=int(data.get("retries", 0)),
        retry_delay=float(data.get("retry_delay", 0.0)),
        condition=data.get("condition"),
        on_failure=data.get("on_failure", "fail"),
        timeout_seconds=data.get("timeout_seconds"),
    )


def workflow_to_dict(workflow):
    return {
        "id": workflow.id, "name": workflow.name,
        "description": workflow.description,
        "variables": workflow.variables, "tags": list(workflow.tags),
        "enabled": workflow.enabled, "version": workflow.version,
        "created_at": workflow.created_at, "updated_at": workflow.updated_at,
        "steps": [step_to_dict(s) for s in workflow.steps],
    }


def workflow_from_dict(data):
    if not isinstance(data, dict):
        raise ValidationError("workflow definition must be an object")
    if "name" not in data:
        raise ValidationError("workflow definition requires a name")
    workflow = Workflow(
        name=data["name"],
        steps=[step_from_dict(s) for s in data.get("steps", [])],
        description=data.get("description", ""),
        variables=data.get("variables") or {},
        tags=list(data.get("tags") or []),
        enabled=bool(data.get("enabled", True)),
        version=int(data.get("version", 1)),
    )
    if data.get("id"):
        workflow.id = data["id"]
    if data.get("created_at"):
        workflow.created_at = data["created_at"]
    if data.get("updated_at"):
        workflow.updated_at = data["updated_at"]
    return workflow


def run_to_dict(run):
    return {
        "id": run.id, "workflow_id": run.workflow_id,
        "workflow_name": run.workflow_name, "status": run.status.value,
        "inputs": run.inputs, "error": run.error, "trigger": run.trigger,
        "started_at": run.started_at, "finished_at": run.finished_at,
        "duration_ms": run.duration_ms, "counts": run.counts(),
        "step_results": {
            sid: {"step_id": r.step_id, "status": r.status.value,
                  "output": r.output, "error": r.error, "attempts": r.attempts,
                  "started_at": r.started_at, "finished_at": r.finished_at,
                  "duration_ms": r.duration_ms}
            for sid, r in run.step_results.items()
        },
    }


def run_from_dict(data):
    run = RunRecord(
        workflow_id=data["workflow_id"], workflow_name=data.get("workflow_name", ""),
        inputs=data.get("inputs") or {}, error=data.get("error"),
        trigger=data.get("trigger", "manual"),
        started_at=data.get("started_at"), finished_at=data.get("finished_at"),
    )
    if data.get("id"):
        run.id = data["id"]
    run.status = RunStatus(data.get("status", "pending"))
    for sid, r in (data.get("step_results") or {}).items():
        run.step_results[sid] = StepResult(
            step_id=r.get("step_id", sid), status=StepStatus(r.get("status", "pending")),
            output=r.get("output"), error=r.get("error"),
            attempts=int(r.get("attempts", 0)),
            started_at=r.get("started_at"), finished_at=r.get("finished_at"))
    return run


def dumps_workflow(workflow, indent=2):
    return json.dumps(workflow_to_dict(workflow), indent=indent, default=str)


def loads_workflow(text):
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValidationError(f"invalid workflow JSON: {exc}") from exc
    return workflow_from_dict(data)
