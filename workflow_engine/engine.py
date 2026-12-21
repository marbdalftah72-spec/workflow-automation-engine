"""The execution engine: ordered, conditional, retrying step runner."""
from __future__ import annotations

import time

from .actions import default_registry
from .conditions import evaluate
from .errors import ConditionError, ExecutionError, ValidationError
from .events import EventBus
from .graph import layers, topological_sort
from .metrics import MetricsCollector
from .models import RunRecord, RunStatus, StepResult, StepStatus
from .retry import RetryPolicy, execute_with_retry
from .validation import assert_valid, validate_inputs
from .variables import render_value


class WorkflowEngine:
    def __init__(self, registry=None, store=None, event_bus=None, metrics=None):
        self.registry = registry or default_registry()
        self.store = store
        self.events = event_bus or EventBus()
        self.metrics = metrics or MetricsCollector()

    def register(self, name, handler=None, description=""):
        return self.registry.register(name, handler, description=description)

    def plan(self, workflow):
        """Validate and return execution layers (list of step-id lists)."""
        assert_valid(workflow, registry=self.registry)
        return [[s.id for s in layer] for layer in layers(workflow.steps)]

    def dry_run(self, workflow, inputs=None):
        """Return a plan summary without executing any handler."""
        plan = self.plan(workflow)
        return {
            "workflow": workflow.name,
            "steps": len(workflow.steps),
            "layers": plan,
            "order": [sid for layer in plan for sid in layer],
            "inputs": dict(inputs or {}),
            "actions": sorted({s.action for s in workflow.steps}),
        }

    def run(self, workflow, inputs=None, trigger="manual"):
        assert_valid(workflow, registry=self.registry)
        input_errors = validate_inputs(workflow, inputs)
        if input_errors:
            raise ValidationError("; ".join(input_errors), errors=input_errors)
        if not workflow.enabled:
            raise ExecutionError(f"workflow {workflow.name!r} is disabled")

        context = dict(workflow.variables)
        context.update(inputs or {})
        context["steps"] = {}
        run = RunRecord(workflow_id=workflow.id, workflow_name=workflow.name,
                        inputs=dict(inputs or {}), status=RunStatus.RUNNING,
                        started_at=time.time(), trigger=trigger)
        self.events.publish("run.started", {"run_id": run.id, "workflow": workflow.name})
        failed = False
        partial = False

        for step in topological_sort(workflow.steps):
            result = StepResult(step_id=step.id)
            run.step_results[step.id] = result

            blocked = [d for d in step.depends_on
                       if run.step_results[d].status in (StepStatus.FAILED, StepStatus.SKIPPED)]
            # A skipped dependency (condition false) does not block; failed does.
            failed_deps = [d for d in step.depends_on
                           if run.step_results[d].status == StepStatus.FAILED]
            if failed_deps:
                result.status = StepStatus.SKIPPED
                result.error = f"dependency failed: {', '.join(failed_deps)}"
                self.events.publish("step.skipped", {"run_id": run.id, "step": step.id})
                continue
            _ = blocked  # documented above; only failures block

            try:
                if not evaluate(step.condition, context):
                    result.status = StepStatus.SKIPPED
                    result.error = "condition not met"
                    self.events.publish("step.skipped", {"run_id": run.id, "step": step.id})
                    context["steps"][step.id] = {"output": None, "status": "skipped"}
                    continue
            except ConditionError as exc:
                result.status = StepStatus.FAILED
                result.error = str(exc)
                failed = True
                if step.on_failure == "fail":
                    break
                partial = True
                continue

            result.status = StepStatus.RUNNING
            result.started_at = time.time()
            self.events.publish("step.started", {"run_id": run.id, "step": step.id})
            handler = self.registry.get(step.action)
            policy = RetryPolicy.from_step(step)

            def attempt(step=step, handler=handler):
                params = render_value(step.params, context)
                return handler(params, context)

            try:
                output, attempts = execute_with_retry(attempt, policy)
                result.output = output
                result.attempts = attempts
                result.status = StepStatus.SUCCEEDED
                context["steps"][step.id] = {"output": output, "status": "succeeded"}
                self.events.publish("step.succeeded",
                                    {"run_id": run.id, "step": step.id, "attempts": attempts})
            except Exception as exc:  # handler failure is data, not a crash
                result.status = StepStatus.FAILED
                result.error = str(exc)
                result.attempts = getattr(exc, "attempts", 1)
                context["steps"][step.id] = {"output": None, "status": "failed",
                                             "error": str(exc)}
                self.events.publish("step.failed",
                                    {"run_id": run.id, "step": step.id, "error": str(exc)})
                if step.on_failure == "continue":
                    partial = True
                else:
                    failed = True
                    result.finished_at = time.time()
                    break
            result.finished_at = time.time()

        # Steps never reached (after a hard failure) are marked skipped.
        for step in workflow.steps:
            if step.id not in run.step_results:
                run.step_results[step.id] = StepResult(
                    step_id=step.id, status=StepStatus.SKIPPED,
                    error="not reached")

        run.finished_at = time.time()
        run.context = {k: v for k, v in context.items() if not k.startswith("_flaky_")}
        if failed:
            run.status = RunStatus.FAILED
            run.error = next((r.error for r in run.step_results.values()
                              if r.status == StepStatus.FAILED), "run failed")
        elif partial:
            run.status = RunStatus.PARTIAL
        else:
            run.status = RunStatus.SUCCEEDED
        self.events.publish("run.finished", {"run_id": run.id, "status": run.status.value})
        self.metrics.record_run(run, workflow)
        if self.store is not None:
            self.store.save_run(run)
        return run
