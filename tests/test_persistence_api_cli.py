import io
import json
import os
import tempfile
import unittest

from workflow_engine import Step, Workflow, WorkflowEngine, WorkflowService
from workflow_engine.api import make_wsgi_app
from workflow_engine.cli import main
from workflow_engine.errors import NotFoundError
from workflow_engine.persistence import InMemoryStore, JsonStore
from workflow_engine.serialization import dumps_workflow, loads_workflow

DEFN = {
    "name": "greet-flow",
    "steps": [
        {"id": "a", "action": "concat", "params": {"parts": ["Hi ", "{{ name }}"]}},
        {"id": "b", "action": "upper", "params": {"value": "{{ steps.a.output }}"},
         "depends_on": ["a"]},
    ],
}


def call_wsgi(app, method, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else b""
    environ = {"REQUEST_METHOD": method, "PATH_INFO": path,
               "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body)}
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
    chunks = app(environ, start_response)
    return captured["status"], json.loads(b"".join(chunks))


class PersistenceTests(unittest.TestCase):
    def test_in_memory_round_trip(self):
        store = InMemoryStore()
        wf = Workflow(name="w", steps=[Step(id="a", action="echo")], tags=["t"])
        store.save_workflow(wf)
        self.assertEqual(store.get_workflow(wf.id).name, "w")
        self.assertEqual(store.get_workflow("w").id, wf.id)  # by name
        self.assertEqual(len(store.list_workflows(tag="t")), 1)
        self.assertEqual(len(store.list_workflows(tag="no")), 0)
        store.delete_workflow(wf.id)
        with self.assertRaises(NotFoundError):
            store.get_workflow(wf.id)

    def test_json_store_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "store.json")
            store = JsonStore(path)
            wf = Workflow(name="persisted", steps=[Step(id="a", action="echo",
                                                        params={"value": 1})])
            store.save_workflow(wf)
            run = WorkflowEngine(store=store).run(wf)
            reopened = JsonStore(path)
            self.assertEqual(reopened.get_workflow(wf.id).name, "persisted")
            self.assertEqual(reopened.get_run(run.id).status.value, "succeeded")
            self.assertEqual(len(reopened.list_runs(workflow_id=wf.id)), 1)

    def test_serialization_round_trip(self):
        wf = loads_workflow(json.dumps(DEFN))
        again = loads_workflow(dumps_workflow(wf))
        self.assertEqual(again.name, "greet-flow")
        self.assertEqual(again.steps[1].depends_on, ["a"])


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.service = WorkflowService()

    def test_crud_and_run(self):
        created = self.service.create_workflow(DEFN)
        wid = created["id"]
        self.assertEqual(self.service.get_workflow(wid)["name"], "greet-flow")
        run = self.service.run_workflow(wid, {"name": "Sam"})
        self.assertEqual(run["status"], "succeeded")
        self.assertEqual(run["step_results"]["b"]["output"], "HI SAM")
        self.assertEqual(len(self.service.list_runs(wid)), 1)
        self.assertEqual(self.service.stats(wid)["success_rate"], 1.0)
        updated = self.service.update_workflow(wid, {**DEFN, "description": "v2"})
        self.assertEqual(updated["version"], created["version"] + 1)
        self.service.delete_workflow(wid)
        with self.assertRaises(NotFoundError):
            self.service.get_workflow(wid)

    def test_health_actions_metrics(self):
        self.assertEqual(self.service.health()["status"], "ok")
        names = [a["name"] for a in self.service.list_actions()]
        self.assertIn("echo", names)
        self.assertIn("runs_recorded", self.service.metrics())

    def test_plan(self):
        created = self.service.create_workflow(DEFN)
        plan = self.service.plan_workflow(created["id"])
        self.assertEqual(plan["order"], ["a", "b"])


class WsgiTests(unittest.TestCase):
    def setUp(self):
        self.app = make_wsgi_app(WorkflowService())

    def test_health_and_404(self):
        status, body = call_wsgi(self.app, "GET", "/health")
        self.assertTrue(status.startswith("200"))
        self.assertEqual(body["status"], "ok")
        status, _ = call_wsgi(self.app, "GET", "/nope")
        self.assertTrue(status.startswith("404"))

    def test_workflow_lifecycle_over_http(self):
        status, created = call_wsgi(self.app, "POST", "/workflows", DEFN)
        self.assertTrue(status.startswith("201"))
        wid = created["id"]
        status, run = call_wsgi(self.app, "POST", f"/workflows/{wid}/run",
                                {"inputs": {"name": "Jo"}})
        self.assertEqual(run["status"], "succeeded")
        status, runs = call_wsgi(self.app, "GET", "/runs")
        self.assertEqual(len(runs["runs"]), 1)
        status, _ = call_wsgi(self.app, "DELETE", f"/workflows/{wid}")
        self.assertTrue(status.startswith("200"))
        status, _ = call_wsgi(self.app, "GET", f"/workflows/{wid}")
        self.assertTrue(status.startswith("404"))

    def test_invalid_workflow_400(self):
        status, body = call_wsgi(self.app, "POST", "/workflows",
                                 {"name": "x", "steps": [{"id": "a", "action": "nope"}]})
        self.assertTrue(status.startswith("400"))
        self.assertIn("error", body)


class CliTests(unittest.TestCase):
    def test_example_validate_run_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            wf_path = os.path.join(tmp, "wf.json")
            store = os.path.join(tmp, "store.json")
            out = io.StringIO()
            self.assertEqual(main(["--store", store, "example", wf_path], out=out), 0)
            self.assertTrue(os.path.exists(wf_path))
            self.assertEqual(main(["--store", store, "validate", wf_path], out=out), 0)
            self.assertEqual(main(["--store", store, "plan", wf_path], out=out), 0)
            self.assertEqual(main(["--store", store, "run", wf_path,
                                   "--input", "name=World"], out=out), 0)
            self.assertIn("HELLO WORLD", out.getvalue())
            out2 = io.StringIO()
            self.assertEqual(main(["--store", store, "list"], out=out2), 0)
            self.assertIn("daily-report", out2.getvalue())
            out3 = io.StringIO()
            self.assertEqual(main(["--store", store, "runs"], out=out3), 0)
            self.assertIn("succeeded", out3.getvalue())

    def test_actions_and_bad_file(self):
        out = io.StringIO()
        self.assertEqual(main(["actions"], out=out), 0)
        self.assertIn("echo", out.getvalue())
        self.assertEqual(main(["validate", "/nonexistent/wf.json"], out=io.StringIO()), 2)


if __name__ == "__main__":
    unittest.main()
