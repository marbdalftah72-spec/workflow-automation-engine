"""In-process metrics: run/step counters and duration aggregates."""
from __future__ import annotations

import threading
from collections import Counter


class MetricsCollector:
    def __init__(self):
        self._lock = threading.Lock()
        self.run_counts = Counter()
        self.step_counts = Counter()
        self.action_counts = Counter()
        self.total_duration_ms = 0.0
        self.runs_recorded = 0

    def record_run(self, run, workflow=None):
        with self._lock:
            self.run_counts[run.status.value] += 1
            self.runs_recorded += 1
            self.total_duration_ms += run.duration_ms
            actions = {}
            if workflow is not None:
                actions = {s.id: s.action for s in workflow.steps}
            for sid, result in run.step_results.items():
                self.step_counts[result.status.value] += 1
                if sid in actions:
                    self.action_counts[actions[sid]] += 1

    def snapshot(self):
        with self._lock:
            total = self.runs_recorded
            succeeded = self.run_counts.get("succeeded", 0)
            return {
                "runs_recorded": total,
                "run_counts": dict(self.run_counts),
                "step_counts": dict(self.step_counts),
                "action_counts": dict(self.action_counts),
                "success_rate": round(succeeded / total, 4) if total else 0.0,
                "avg_duration_ms": round(self.total_duration_ms / total, 3) if total else 0.0,
            }

    def reset(self):
        with self._lock:
            self.run_counts.clear()
            self.step_counts.clear()
            self.action_counts.clear()
            self.total_duration_ms = 0.0
            self.runs_recorded = 0
