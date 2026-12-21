"""Core domain models: workflows, steps, runs, and step results."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PARTIAL = "partial"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


def new_id(prefix="id"):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


@dataclass
class Step:
    id: str
    action: str
    name: str = ""
    params: dict = field(default_factory=dict)
    depends_on: list = field(default_factory=list)
    retries: int = 0
    retry_delay: float = 0.0
    condition: str | None = None
    on_failure: str = "fail"  # "fail" or "continue"
    timeout_seconds: float | None = None

    def __post_init__(self):
        if not self.name:
            self.name = self.id
        self.params = dict(self.params or {})
        self.depends_on = list(self.depends_on or [])


@dataclass
class Workflow:
    name: str
    steps: list = field(default_factory=list)
    id: str = field(default_factory=lambda: new_id("wf"))
    description: str = ""
    variables: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)
    enabled: bool = True
    version: int = 1
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def step_ids(self):
        return [s.id for s in self.steps]

    def get_step(self, step_id):
        for step in self.steps:
            if step.id == step_id:
                return step
        return None

    def add_step(self, step):
        self.steps.append(step)
        self.updated_at = time.time()
        return step

    def remove_step(self, step_id):
        before = len(self.steps)
        self.steps = [s for s in self.steps if s.id != step_id]
        return len(self.steps) != before

    def touch(self):
        self.updated_at = time.time()
        self.version += 1


@dataclass
class StepResult:
    step_id: str
    status: StepStatus = StepStatus.PENDING
    output: Any = None
    error: str | None = None
    attempts: int = 0
    started_at: float | None = None
    finished_at: float | None = None

    @property
    def duration_ms(self):
        if self.started_at is None or self.finished_at is None:
            return 0.0
        return round((self.finished_at - self.started_at) * 1000, 3)

    @property
    def succeeded(self):
        return self.status == StepStatus.SUCCEEDED


@dataclass
class RunRecord:
    workflow_id: str
    workflow_name: str = ""
    id: str = field(default_factory=lambda: new_id("run"))
    status: RunStatus = RunStatus.PENDING
    inputs: dict = field(default_factory=dict)
    context: dict = field(default_factory=dict)
    step_results: dict = field(default_factory=dict)
    error: str | None = None
    started_at: float | None = None
    finished_at: float | None = None
    trigger: str = "manual"

    @property
    def duration_ms(self):
        if self.started_at is None or self.finished_at is None:
            return 0.0
        return round((self.finished_at - self.started_at) * 1000, 3)

    @property
    def succeeded(self):
        return self.status == RunStatus.SUCCEEDED

    def counts(self):
        result = {s.value: 0 for s in StepStatus}
        for r in self.step_results.values():
            result[r.status.value] += 1
        return result

    def outputs(self):
        return {sid: r.output for sid, r in self.step_results.items()
                if r.status == StepStatus.SUCCEEDED}
