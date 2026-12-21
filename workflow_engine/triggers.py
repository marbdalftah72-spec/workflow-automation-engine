"""Triggers: manual, interval, webhook payload matching, and events."""
from __future__ import annotations

import time

from .conditions import evaluate
from .errors import ConditionError


class Trigger:
    type = "base"

    def __init__(self, workflow_id, inputs=None):
        self.workflow_id = workflow_id
        self.inputs = dict(inputs or {})

    def should_fire(self, event=None, now=None):
        raise NotImplementedError

    def describe(self):
        return {"type": self.type, "workflow_id": self.workflow_id, "inputs": self.inputs}


class ManualTrigger(Trigger):
    type = "manual"

    def should_fire(self, event=None, now=None):
        return bool(event and event.get("manual"))


class IntervalTrigger(Trigger):
    type = "interval"

    def __init__(self, workflow_id, interval_seconds, inputs=None, start_at=None):
        super().__init__(workflow_id, inputs)
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self.interval_seconds = interval_seconds
        self.last_fired_at = start_at

    def should_fire(self, event=None, now=None):
        now = time.time() if now is None else now
        if self.last_fired_at is None or now - self.last_fired_at >= self.interval_seconds:
            self.last_fired_at = now
            return True
        return False


class WebhookTrigger(Trigger):
    """Fires when a payload arrives at `path`, optionally matching a condition."""

    type = "webhook"

    def __init__(self, workflow_id, path, condition=None, inputs=None):
        super().__init__(workflow_id, inputs)
        self.path = path
        self.condition = condition

    def should_fire(self, event=None, now=None):
        if not event or event.get("path") != self.path:
            return False
        payload = event.get("payload") or {}
        if not self.condition:
            return True
        try:
            return evaluate(self.condition, {"payload": payload, **payload})
        except ConditionError:
            return False

    def inputs_for(self, event):
        merged = dict(self.inputs)
        merged.update((event or {}).get("payload") or {})
        return merged


class EventTrigger(Trigger):
    type = "event"

    def __init__(self, workflow_id, event_type, inputs=None):
        super().__init__(workflow_id, inputs)
        self.event_type = event_type

    def should_fire(self, event=None, now=None):
        return bool(event and event.get("type") == self.event_type)


class TriggerManager:
    def __init__(self):
        self.triggers = []

    def add(self, trigger):
        self.triggers.append(trigger)
        return trigger

    def dispatch(self, event, engine, store, now=None):
        """Fire matching triggers; returns RunRecords produced."""
        runs = []
        for trigger in self.triggers:
            if trigger.should_fire(event, now=now):
                inputs = (trigger.inputs_for(event)
                          if isinstance(trigger, WebhookTrigger) else dict(trigger.inputs))
                workflow = store.get_workflow(trigger.workflow_id)
                runs.append(engine.run(workflow, inputs=inputs,
                                       trigger=trigger.type))
        return runs

    def describe(self):
        return [t.describe() for t in self.triggers]
