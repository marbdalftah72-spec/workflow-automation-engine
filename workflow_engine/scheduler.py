"""Scheduling: interval jobs and a small 5-field cron matcher."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime

from .errors import ValidationError


def parse_cron_field(field_text, low, high):
    """Parse one cron field into a set of matching ints.

    Supports *, */n, a, a-b, a-b/n, and comma lists of those.
    """
    values = set()
    for part in str(field_text).split(","):
        part = part.strip()
        if not part:
            raise ValidationError(f"empty cron field part in {field_text!r}")
        step = 1
        if "/" in part:
            part, step_text = part.split("/", 1)
            step = int(step_text)
            if step <= 0:
                raise ValidationError("cron step must be positive")
        if part == "*":
            start, end = low, high
        elif "-" in part:
            start_text, end_text = part.split("-", 1)
            start, end = int(start_text), int(end_text)
        else:
            start = end = int(part)
        if start < low or end > high or start > end:
            raise ValidationError(f"cron value out of range [{low},{high}]: {part!r}")
        values.update(range(start, end + 1, step))
    return values


def cron_matches(expression, moment):
    """True if a datetime matches a 'minute hour dom month dow' cron expr.

    Day-of-week: 0 and 7 are Sunday (Python weekday: Monday=0..Sunday=6,
    converted here to cron numbering Sunday=0..Saturday=6).
    """
    fields = str(expression).split()
    if len(fields) != 5:
        raise ValidationError("cron expression needs 5 fields: minute hour day month weekday")
    minute, hour, dom, month, dow = fields
    cron_dow = (moment.weekday() + 1) % 7
    checks = [
        (minute, moment.minute, 0, 59), (hour, moment.hour, 0, 23),
        (dom, moment.day, 1, 31), (month, moment.month, 1, 12),
    ]
    for text, value, low, high in checks:
        if value not in parse_cron_field(text, low, high):
            return False
    dow_values = parse_cron_field(dow, 0, 7)
    if 7 in dow_values:
        dow_values.add(0)
    return cron_dow in dow_values


@dataclass
class ScheduledJob:
    workflow_id: str
    interval_seconds: float | None = None
    cron: str | None = None
    inputs: dict = field(default_factory=dict)
    enabled: bool = True
    last_run_at: float | None = None
    next_run_at: float | None = None
    id: str = ""

    def __post_init__(self):
        if self.interval_seconds is None and not self.cron:
            raise ValidationError("job needs interval_seconds or cron")
        if self.interval_seconds is not None and self.interval_seconds <= 0:
            raise ValidationError("interval_seconds must be positive")
        if self.cron:
            cron_matches(self.cron, datetime.now())  # validate eagerly
        if not self.id:
            self.id = f"job_{self.workflow_id}"
        if self.next_run_at is None and self.interval_seconds:
            self.next_run_at = time.time() + self.interval_seconds

    def is_due(self, now=None):
        if not self.enabled:
            return False
        now = time.time() if now is None else now
        if self.cron:
            moment = datetime.fromtimestamp(now).replace(second=0, microsecond=0)
            last_minute = None
            if self.last_run_at:
                last_minute = datetime.fromtimestamp(self.last_run_at).replace(
                    second=0, microsecond=0)
            return cron_matches(self.cron, moment) and last_minute != moment
        return self.next_run_at is not None and now >= self.next_run_at

    def mark_run(self, now=None):
        now = time.time() if now is None else now
        self.last_run_at = now
        if self.interval_seconds:
            self.next_run_at = now + self.interval_seconds


class Scheduler:
    def __init__(self):
        self.jobs = {}

    def add(self, job):
        self.jobs[job.id] = job
        return job

    def remove(self, job_id):
        return self.jobs.pop(job_id, None) is not None

    def due_jobs(self, now=None):
        return [j for j in self.jobs.values() if j.is_due(now)]

    def tick(self, engine, store, now=None):
        """Run every due job once; returns the list of RunRecords."""
        runs = []
        for job in self.due_jobs(now):
            workflow = store.get_workflow(job.workflow_id)
            runs.append(engine.run(workflow, inputs=dict(job.inputs), trigger="schedule"))
            job.mark_run(now)
        return runs

    def describe(self):
        return [{"id": j.id, "workflow_id": j.workflow_id,
                 "interval_seconds": j.interval_seconds, "cron": j.cron,
                 "enabled": j.enabled, "last_run_at": j.last_run_at,
                 "next_run_at": j.next_run_at} for j in self.jobs.values()]
