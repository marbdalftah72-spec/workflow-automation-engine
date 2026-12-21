"""Workflow Automation Engine — define, validate, schedule, and run
multi-step automation workflows with dependencies, conditions, retries,
templating, persistence, reporting, a CLI, and an HTTP API.

Standard library only. Quick start::

    from workflow_engine import Workflow, Step, WorkflowEngine
    wf = Workflow(name="demo", steps=[Step(id="a", action="echo",
                                           params={"value": "hi"})])
    run = WorkflowEngine().run(wf)
    assert run.succeeded
"""
from .actions import default_registry
from .api import WorkflowService, make_wsgi_app
from .conditions import evaluate
from .engine import WorkflowEngine
from .errors import (ConditionError, CycleError, ExecutionError, NotFoundError,
                     PersistenceError, RegistryError, TemplateError,
                     ValidationError, WorkflowError)
from .events import Event, EventBus
from .graph import layers, topological_sort
from .metrics import MetricsCollector
from .models import RunRecord, RunStatus, Step, StepResult, StepStatus, Workflow
from .persistence import InMemoryStore, JsonStore
from .registry import TaskRegistry
from .reporting import render_markdown, render_text, summarize_run, workflow_stats
from .scheduler import ScheduledJob, Scheduler, cron_matches
from .serialization import (dumps_workflow, loads_workflow, workflow_from_dict,
                            workflow_to_dict)
from .triggers import (EventTrigger, IntervalTrigger, ManualTrigger,
                       TriggerManager, WebhookTrigger)
from .validation import validate_workflow

__version__ = "1.0.0"
__all__ = [
    "Workflow", "Step", "RunRecord", "StepResult", "RunStatus", "StepStatus",
    "WorkflowEngine", "WorkflowService", "make_wsgi_app", "TaskRegistry",
    "default_registry", "InMemoryStore", "JsonStore", "EventBus", "Event",
    "MetricsCollector", "Scheduler", "ScheduledJob", "cron_matches",
    "TriggerManager", "ManualTrigger", "IntervalTrigger", "WebhookTrigger",
    "EventTrigger", "evaluate", "validate_workflow", "topological_sort",
    "layers", "workflow_to_dict", "workflow_from_dict", "dumps_workflow",
    "loads_workflow", "summarize_run", "workflow_stats", "render_text",
    "render_markdown", "WorkflowError", "ValidationError", "ExecutionError",
    "NotFoundError", "CycleError", "ConditionError", "TemplateError",
    "PersistenceError", "RegistryError", "__version__",
]
