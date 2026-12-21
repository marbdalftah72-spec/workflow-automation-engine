import json
import unittest

from workflow_engine import Step, Workflow, WorkflowEngine
from workflow_engine.actions import default_registry
from workflow_engine.errors import NotFoundError, RegistryError
from workflow_engine.events import EventBus
from workflow_engine.metrics import MetricsCollector
from workflow_engine.reporting import (render_json, render_markdown,
                                       render_text, slowest_steps,
                                       summarize_run, workflow_stats)
from workflow_engine.retry import RetryPolicy, execute_with_retry


def run_demo():
    wf = Workflow(name="rep", steps=[
        Step(id="a", action="add", params={"values": [2, 3]}),
        Step(id="b", action="fail", on_failure="continue"),
    ])
    return WorkflowEngine().run(wf)


class ReportingTests(unittest.TestCase):
    def test_summarize(self):
        summary = summarize_run(run_demo())
        self.assertEqual(summary["status"], "partial")
        self.assertEqual(summary["outputs"], {"a": 5})
        self.assertEqual(summary["failed_steps"], ["b"])

    def test_workflow_stats(self):
        runs = [run_demo(), run_demo()]
        stats = workflow_stats(runs)
        self.assertEqual(stats["total_runs"], 2)
        self.assertEqual(stats["success_rate"], 0.0)
        self.assertEqual(workflow_stats([])["total_runs"], 0)

    def test_renderers(self):
        run = run_demo()
        self.assertIn("partial", render_text(run))
        md = render_markdown(run)
        self.assertIn("| a | succeeded |", md)
        data = json.loads(render_json(run))
        self.assertEqual(data["workflow_name"], "rep")

    def test_slowest_steps(self):
        slowest = slowest_steps(run_demo(), limit=1)
        self.assertEqual(len(slowest), 1)
        self.assertIn("duration_ms", slowest[0])


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.registry = default_registry()
        self.ctx = {}

    def call(self, name, params):
        return self.registry.get(name)(params, self.ctx)

    def test_text_actions(self):
        self.assertEqual(self.call("upper", {"value": "ab"}), "AB")
        self.assertEqual(self.call("lower", {"value": "AB"}), "ab")
        self.assertEqual(self.call("concat", {"parts": [1, "-", 2]}), "1-2")

    def test_math_and_list_actions(self):
        self.assertEqual(self.call("add", {"values": [1, 2, 3]}), 6)
        self.assertEqual(self.call("multiply", {"values": [2, 3, 4]}), 24)
        self.assertEqual(self.call("count", {"value": "abcd"}), 4)
        self.assertEqual(self.call("filter_list", {"value": [0, 1, 2]}), [1, 2])
        self.assertEqual(self.call("sort_list", {"value": [3, 1], "reverse": True}), [3, 1])
        self.assertEqual(self.call("map_field", {"value": [{"x": 1}, {"x": 2}],
                                                 "field": "x"}), [1, 2])

    def test_json_and_hash_actions(self):
        self.assertEqual(self.call("json_parse", {"value": '{"a": 1}'}), {"a": 1})
        self.assertEqual(self.call("json_stringify", {"value": {"b": 1}}), '{"b": 1}')
        digest = self.call("hash_value", {"value": "abc"})
        self.assertEqual(len(digest), 64)
        self.assertEqual(self.call("merge_dicts", {"dicts": [{"a": 1}, {"a": 2, "b": 3}]}),
                         {"a": 2, "b": 3})

    def test_registry_errors(self):
        with self.assertRaises(NotFoundError):
            self.registry.get("missing")
        with self.assertRaises(RegistryError):
            self.registry.register("echo", lambda p, c: None)
        self.registry.unregister("noop")
        self.assertNotIn("noop", self.registry)


class RetryEventMetricTests(unittest.TestCase):
    def test_retry_policy_delays(self):
        policy = RetryPolicy(max_attempts=4, base_delay=0.5, multiplier=2)
        self.assertEqual([policy.delay_for(i) for i in (1, 2, 3)], [0.5, 1.0, 2.0])

    def test_execute_with_retry_sleeps(self):
        sleeps, calls = [], {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("no")
            return "ok"
        result, attempts = execute_with_retry(
            flaky, RetryPolicy(max_attempts=3, base_delay=0.1),
            sleeper=sleeps.append)
        self.assertEqual((result, attempts), ("ok", 3))
        self.assertEqual(sleeps, [0.1, 0.2])

    def test_event_bus_wildcard_and_unsubscribe(self):
        bus, seen = EventBus(), []
        handler = lambda e: seen.append(e.type)  # noqa: E731
        bus.subscribe("*", handler)
        bus.publish("a.b", {"x": 1})
        bus.publish("c.d")
        self.assertEqual(seen, ["a.b", "c.d"])
        self.assertEqual(len(bus.events_of("a.b")), 1)
        self.assertTrue(bus.unsubscribe("*", handler))
        bus.publish("e.f")
        self.assertEqual(len(seen), 2)

    def test_metrics_reset(self):
        metrics = MetricsCollector()
        metrics.record_run(run_demo())
        self.assertEqual(metrics.snapshot()["runs_recorded"], 1)
        metrics.reset()
        self.assertEqual(metrics.snapshot()["runs_recorded"], 0)


if __name__ == "__main__":
    unittest.main()
