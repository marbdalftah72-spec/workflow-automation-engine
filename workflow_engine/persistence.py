"""Persistence: in-memory and JSON-file stores with one interface."""
from __future__ import annotations

import json
import os
import tempfile
import threading

from .errors import NotFoundError, PersistenceError
from .serialization import run_from_dict, run_to_dict, workflow_from_dict, workflow_to_dict


class InMemoryStore:
    def __init__(self):
        self._workflows = {}
        self._runs = {}
        self._lock = threading.Lock()

    def save_workflow(self, workflow):
        with self._lock:
            self._workflows[workflow.id] = workflow_to_dict(workflow)
        return workflow

    def get_workflow(self, workflow_id):
        data = self._workflows.get(workflow_id)
        if data is None:  # allow lookup by name too
            for candidate in self._workflows.values():
                if candidate["name"] == workflow_id:
                    data = candidate
                    break
        if data is None:
            raise NotFoundError(f"workflow not found: {workflow_id}")
        return workflow_from_dict(json.loads(json.dumps(data)))

    def list_workflows(self, tag=None):
        items = [workflow_from_dict(json.loads(json.dumps(d)))
                 for d in self._workflows.values()]
        if tag:
            items = [w for w in items if tag in w.tags]
        return sorted(items, key=lambda w: w.name)

    def delete_workflow(self, workflow_id):
        if workflow_id not in self._workflows:
            raise NotFoundError(f"workflow not found: {workflow_id}")
        del self._workflows[workflow_id]
        return True

    def save_run(self, run):
        with self._lock:
            self._runs[run.id] = run_to_dict(run)
        return run

    def get_run(self, run_id):
        if run_id not in self._runs:
            raise NotFoundError(f"run not found: {run_id}")
        return run_from_dict(json.loads(json.dumps(self._runs[run_id], default=str)))

    def list_runs(self, workflow_id=None, limit=100):
        runs = [run_from_dict(json.loads(json.dumps(d, default=str)))
                for d in self._runs.values()]
        if workflow_id:
            runs = [r for r in runs if r.workflow_id == workflow_id]
        runs.sort(key=lambda r: r.started_at or 0, reverse=True)
        return runs[:limit]


class JsonStore(InMemoryStore):
    """File-backed store: one JSON document, written atomically."""

    def __init__(self, path):
        super().__init__()
        self.path = str(path)
        self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            raise PersistenceError(f"cannot read store {self.path}: {exc}") from exc
        self._workflows = data.get("workflows", {})
        self._runs = data.get("runs", {})

    def _flush(self):
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"workflows": self._workflows, "runs": self._runs},
                          fh, indent=2, default=str)
            os.replace(tmp, self.path)
        except OSError as exc:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise PersistenceError(f"cannot write store {self.path}: {exc}") from exc

    def save_workflow(self, workflow):
        super().save_workflow(workflow)
        self._flush()
        return workflow

    def delete_workflow(self, workflow_id):
        super().delete_workflow(workflow_id)
        self._flush()
        return True

    def save_run(self, run):
        super().save_run(run)
        self._flush()
        return run
