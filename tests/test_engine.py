import unittest

from workflow_engine import Step, Workflow, WorkflowEngine
from workflow_engine.errors import ExecutionError, ValidationError
from workflow_engine.models import RunStatus, StepStatus


def simple():
    return Workflow(name="demo", variables={"greeting": "Hello"}, steps=[
        Step(id="greet", action="concat",
             params={"parts": ["{{ greeting }}", " ", "{{ name }}"]}),
        Step(id="shout", action="upper",
             params={"value": "{{ steps.greet.output }}"}, depends_on=["greet"]),
    ])


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = WorkflowEngine()

    def test_run_succeeds_and_templates(self):
        run = self.engine.run(simple(), inputs={"name": "World"})
        self.assertTrue(run.succeeded)
        self.assertEqual(run.outputs()["shout"], "HELLO WORLD")

    def test_input_overrides_variable(self):
        run = self.engine.run(simple(), inputs={"name": "X", "greeting": "Hi"})
        self.assertEqual(run.outputs()["greet"], "Hi X")

    def test_condition_skips_step(self):
        wf = Workflow(name="c", steps=[
            Step(id="a", action="echo", params={"value": 1}),
            Step(id="b", action="echo", params={"value": 2},
                 depends_on=["a"], condition="flag == true"),
        ])
        run = self.engine.run(wf, inputs={"flag": False})
        self.assertEqual(run.step_results["b"].status, StepStatus.SKIPPED)
        self.assertTrue(run.succeeded)

    def test_condition_true_runs(self):
        wf = Workflow(name="c", steps=[
            Step(id="b", action="echo", params={"value": 2}, condition="n > 3")])
        run = self.engine.run(wf, inputs={"n": 5})
        self.assertEqual(run.outputs()["b"], 2)

    def test_failure_stops_dependents(self):
        wf = Workflow(name="f", steps=[
            Step(id="a", action="fail", params={"message": "boom"}),
            Step(id="b", action="echo", params={"value": 1}, depends_on=["a"]),
        ])
        run = self.engine.run(wf)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(run.step_results["b"].status, StepStatus.SKIPPED)
        self.assertIn("boom", run.error)

    def test_on_failure_continue_gives_partial(self):
        wf = Workflow(name="p", steps=[
            Step(id="a", action="fail", on_failure="continue"),
            Step(id="b", action="echo", params={"value": 9}),
        ])
        run = self.engine.run(wf)
        self.assertEqual(run.status, RunStatus.PARTIAL)
        self.assertEqual(run.outputs()["b"], 9)

    def test_retries_eventually_succeed(self):
        wf = Workflow(name="r", steps=[
            Step(id="a", action="flaky", params={"fail_times": 2, "value": "ok"},
                 retries=3)])
        run = self.engine.run(wf)
        self.assertTrue(run.succeeded)
        self.assertEqual(run.step_results["a"].attempts, 3)

    def test_retries_exhausted(self):
        wf = Workflow(name="r", steps=[
            Step(id="a", action="flaky", params={"fail_times": 5}, retries=1)])
        run = self.engine.run(wf)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(run.step_results["a"].attempts, 2)

    def test_custom_handler_registration(self):
        @self.engine.register("double")
        def double(params, context):
            return params["value"] * 2
        wf = Workflow(name="x", steps=[
            Step(id="a", action="double", params={"value": 21})])
        self.assertEqual(self.engine.run(wf).outputs()["a"], 42)

    def test_disabled_workflow_rejected(self):
        wf = simple()
        wf.enabled = False
        with self.assertRaises(ExecutionError):
            self.engine.run(wf, inputs={"name": "x"})

    def test_invalid_workflow_rejected(self):
        wf = Workflow(name="bad", steps=[Step(id="a", action="nope")])
        with self.assertRaises(ValidationError):
            self.engine.run(wf)

    def test_dry_run_plan(self):
        plan = self.engine.dry_run(simple())
        self.assertEqual(plan["order"], ["greet", "shout"])
        self.assertEqual(plan["layers"], [["greet"], ["shout"]])

    def test_events_published(self):
        self.engine.run(simple(), inputs={"name": "E"})
        types = [e.type for e in self.engine.events.history]
        self.assertIn("run.started", types)
        self.assertIn("step.succeeded", types)
        self.assertIn("run.finished", types)

    def test_set_variable_visible_later(self):
        wf = Workflow(name="v", steps=[
            Step(id="a", action="set_variable", params={"name": "x", "value": 7}),
            Step(id="b", action="add", params={"values": ["{{ x }}", 1]},
                 depends_on=["a"]),
        ])
        self.assertEqual(self.engine.run(wf).outputs()["b"], 8)

    def test_metrics_recorded(self):
        self.engine.run(simple(), inputs={"name": "M"})
        snap = self.engine.metrics.snapshot()
        self.assertEqual(snap["runs_recorded"], 1)
        self.assertEqual(snap["success_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
