import time
import unittest
from datetime import datetime

from workflow_engine import Step, Workflow, WorkflowEngine
from workflow_engine.errors import ValidationError
from workflow_engine.persistence import InMemoryStore
from workflow_engine.scheduler import ScheduledJob, Scheduler, cron_matches, parse_cron_field
from workflow_engine.triggers import (EventTrigger, IntervalTrigger,
                                      ManualTrigger, TriggerManager,
                                      WebhookTrigger)


def store_with_workflow():
    store = InMemoryStore()
    wf = Workflow(name="job-wf", steps=[
        Step(id="a", action="echo", params={"value": "{{ msg }}"})])
    store.save_workflow(wf)
    return store, wf


class CronTests(unittest.TestCase):
    def test_parse_field_variants(self):
        self.assertEqual(parse_cron_field("*", 0, 59), set(range(60)))
        self.assertEqual(parse_cron_field("*/15", 0, 59), {0, 15, 30, 45})
        self.assertEqual(parse_cron_field("1-3,10", 0, 59), {1, 2, 3, 10})
        self.assertEqual(parse_cron_field("0-30/10", 0, 59), {0, 10, 20, 30})

    def test_parse_field_out_of_range(self):
        with self.assertRaises((ValidationError, ValueError)):
            parse_cron_field("99", 0, 59)

    def test_cron_matches(self):
        monday_930 = datetime(2026, 12, 21, 9, 30)  # a Monday
        self.assertEqual(monday_930.weekday(), 0)
        self.assertTrue(cron_matches("30 9 * * 1", monday_930))
        self.assertFalse(cron_matches("30 9 * * 2", monday_930))
        self.assertTrue(cron_matches("*/15 * * * *", monday_930))
        self.assertFalse(cron_matches("0 9 * * *", monday_930))

    def test_cron_sunday_seven(self):
        sunday = datetime(2026, 12, 20, 12, 0)
        self.assertEqual(sunday.weekday(), 6)
        self.assertTrue(cron_matches("0 12 * * 7", sunday))
        self.assertTrue(cron_matches("0 12 * * 0", sunday))

    def test_bad_cron_expression(self):
        with self.assertRaises(ValidationError):
            cron_matches("* * *", datetime.now())


class SchedulerTests(unittest.TestCase):
    def test_interval_job_due_and_tick(self):
        store, wf = store_with_workflow()
        engine = WorkflowEngine(store=store)
        scheduler = Scheduler()
        job = scheduler.add(ScheduledJob(workflow_id=wf.id, interval_seconds=60,
                                         inputs={"msg": "tick"}))
        now = time.time()
        self.assertFalse(job.is_due(now))
        runs = scheduler.tick(engine, store, now=now + 61)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].outputs()["a"], "tick")
        self.assertEqual(runs[0].trigger, "schedule")
        self.assertFalse(job.is_due(now + 61))

    def test_disabled_job_never_due(self):
        job = ScheduledJob(workflow_id="x", interval_seconds=1, enabled=False,
                           next_run_at=0)
        self.assertFalse(job.is_due(time.time() + 100))

    def test_job_requires_schedule(self):
        with self.assertRaises(ValidationError):
            ScheduledJob(workflow_id="x")

    def test_remove_and_describe(self):
        scheduler = Scheduler()
        scheduler.add(ScheduledJob(workflow_id="w1", interval_seconds=5))
        self.assertEqual(len(scheduler.describe()), 1)
        self.assertTrue(scheduler.remove("job_w1"))
        self.assertFalse(scheduler.remove("job_w1"))


class TriggerTests(unittest.TestCase):
    def test_manual_and_event(self):
        self.assertTrue(ManualTrigger("w").should_fire({"manual": True}))
        self.assertFalse(ManualTrigger("w").should_fire({}))
        trigger = EventTrigger("w", "order.created")
        self.assertTrue(trigger.should_fire({"type": "order.created"}))
        self.assertFalse(trigger.should_fire({"type": "other"}))

    def test_interval_trigger(self):
        trigger = IntervalTrigger("w", 10, start_at=100.0)
        self.assertFalse(trigger.should_fire(now=105.0))
        self.assertTrue(trigger.should_fire(now=110.0))
        self.assertFalse(trigger.should_fire(now=115.0))

    def test_webhook_condition_and_inputs(self):
        trigger = WebhookTrigger("w", "/hooks/order", condition="payload.total > 100")
        self.assertFalse(trigger.should_fire(
            {"path": "/hooks/order", "payload": {"total": 5}}))
        event = {"path": "/hooks/order", "payload": {"total": 500, "msg": "big"}}
        self.assertTrue(trigger.should_fire(event))
        self.assertEqual(trigger.inputs_for(event)["msg"], "big")
        self.assertFalse(trigger.should_fire({"path": "/other", "payload": {}}))

    def test_trigger_manager_dispatch(self):
        store, wf = store_with_workflow()
        engine = WorkflowEngine(store=store)
        manager = TriggerManager()
        manager.add(WebhookTrigger(wf.id, "/hooks/x"))
        manager.add(ManualTrigger(wf.id, inputs={"msg": "manual"}))
        runs = manager.dispatch({"path": "/hooks/x", "payload": {"msg": "hooked"}},
                                engine, store)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].outputs()["a"], "hooked")
        self.assertEqual(len(manager.describe()), 2)


if __name__ == "__main__":
    unittest.main()
