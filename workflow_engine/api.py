"""API-like service layer plus a stdlib WSGI application.

Routes (WSGI):
  GET    /health
  GET    /actions
  GET    /workflows            POST /workflows
  GET    /workflows/<id>       PUT  /workflows/<id>    DELETE /workflows/<id>
  POST   /workflows/<id>/run   POST /workflows/<id>/plan
  GET    /runs                 GET  /runs/<id>
  GET    /metrics              GET  /stats
"""
from __future__ import annotations

import json

from .engine import WorkflowEngine
from .errors import NotFoundError, ValidationError, WorkflowError
from .persistence import InMemoryStore
from .reporting import summarize_run, workflow_stats
from .serialization import run_to_dict, workflow_from_dict, workflow_to_dict
from .validation import assert_valid


class WorkflowService:
    def __init__(self, store=None, engine=None):
        self.store = store or InMemoryStore()
        self.engine = engine or WorkflowEngine(store=self.store)
        if self.engine.store is None:
            self.engine.store = self.store

    def health(self):
        return {"status": "ok", "workflows": len(self.store.list_workflows()),
                "actions": len(self.engine.registry)}

    def list_actions(self):
        return self.engine.registry.describe()

    def create_workflow(self, data):
        workflow = workflow_from_dict(data)
        assert_valid(workflow, registry=self.engine.registry)
        self.store.save_workflow(workflow)
        return workflow_to_dict(workflow)

    def get_workflow(self, workflow_id):
        return workflow_to_dict(self.store.get_workflow(workflow_id))

    def list_workflows(self, tag=None):
        return [workflow_to_dict(w) for w in self.store.list_workflows(tag=tag)]

    def update_workflow(self, workflow_id, data):
        existing = self.store.get_workflow(workflow_id)
        updated = workflow_from_dict({**data, "id": existing.id})
        assert_valid(updated, registry=self.engine.registry)
        updated.version = existing.version + 1
        self.store.save_workflow(updated)
        return workflow_to_dict(updated)

    def delete_workflow(self, workflow_id):
        self.store.delete_workflow(workflow_id)
        return {"deleted": workflow_id}

    def plan_workflow(self, workflow_id, inputs=None):
        workflow = self.store.get_workflow(workflow_id)
        return self.engine.dry_run(workflow, inputs=inputs)

    def run_workflow(self, workflow_id, inputs=None, trigger="api"):
        workflow = self.store.get_workflow(workflow_id)
        run = self.engine.run(workflow, inputs=inputs or {}, trigger=trigger)
        return run_to_dict(run)

    def get_run(self, run_id):
        return run_to_dict(self.store.get_run(run_id))

    def list_runs(self, workflow_id=None, limit=100):
        return [run_to_dict(r) for r in self.store.list_runs(workflow_id, limit)]

    def run_summary(self, run_id):
        return summarize_run(self.store.get_run(run_id))

    def metrics(self):
        return self.engine.metrics.snapshot()

    def stats(self, workflow_id=None):
        return workflow_stats(self.store.list_runs(workflow_id, limit=10000))


def make_wsgi_app(service=None):
    service = service or WorkflowService()

    def respond(start_response, status, payload):
        body = json.dumps(payload, default=str).encode("utf-8")
        start_response(status, [("Content-Type", "application/json"),
                                ("Content-Length", str(len(body)))])
        return [body]

    def app(environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/").rstrip("/") or "/"
        parts = [p for p in path.split("/") if p]
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        raw = environ["wsgi.input"].read(length) if length else b""
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            return respond(start_response, "400 Bad Request", {"error": "invalid JSON body"})
        try:
            if path == "/health" and method == "GET":
                return respond(start_response, "200 OK", service.health())
            if path == "/actions" and method == "GET":
                return respond(start_response, "200 OK", {"actions": service.list_actions()})
            if path == "/metrics" and method == "GET":
                return respond(start_response, "200 OK", service.metrics())
            if path == "/stats" and method == "GET":
                return respond(start_response, "200 OK", service.stats())
            if parts == ["workflows"]:
                if method == "GET":
                    return respond(start_response, "200 OK",
                                   {"workflows": service.list_workflows()})
                if method == "POST":
                    return respond(start_response, "201 Created",
                                   service.create_workflow(data))
            if len(parts) == 2 and parts[0] == "workflows":
                if method == "GET":
                    return respond(start_response, "200 OK", service.get_workflow(parts[1]))
                if method == "PUT":
                    return respond(start_response, "200 OK",
                                   service.update_workflow(parts[1], data))
                if method == "DELETE":
                    return respond(start_response, "200 OK",
                                   service.delete_workflow(parts[1]))
            if len(parts) == 3 and parts[0] == "workflows" and method == "POST":
                if parts[2] == "run":
                    return respond(start_response, "200 OK",
                                   service.run_workflow(parts[1], data.get("inputs")))
                if parts[2] == "plan":
                    return respond(start_response, "200 OK",
                                   service.plan_workflow(parts[1], data.get("inputs")))
            if parts == ["runs"] and method == "GET":
                return respond(start_response, "200 OK", {"runs": service.list_runs()})
            if len(parts) == 2 and parts[0] == "runs" and method == "GET":
                return respond(start_response, "200 OK", service.get_run(parts[1]))
            return respond(start_response, "404 Not Found", {"error": f"no route {method} {path}"})
        except NotFoundError as exc:
            return respond(start_response, "404 Not Found", {"error": str(exc)})
        except (ValidationError, WorkflowError) as exc:
            return respond(start_response, "400 Bad Request", {"error": str(exc)})

    return app


def serve(host="127.0.0.1", port=8000, service=None):  # pragma: no cover - manual use
    from wsgiref.simple_server import make_server
    with make_server(host, port, make_wsgi_app(service)) as server:
        print(f"serving on http://{host}:{port}")
        server.serve_forever()
