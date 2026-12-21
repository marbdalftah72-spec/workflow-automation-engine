"""Run reporting: summaries, aggregates, text/Markdown/JSON rendering."""
from __future__ import annotations

import json
from collections import Counter

from .serialization import run_to_dict


def summarize_run(run):
    counts = run.counts()
    return {
        "run_id": run.id, "workflow": run.workflow_name,
        "workflow_id": run.workflow_id, "status": run.status.value,
        "duration_ms": run.duration_ms, "counts": counts,
        "outputs": run.outputs(), "error": run.error,
        "failed_steps": [sid for sid, r in run.step_results.items()
                         if r.status.value == "failed"],
        "skipped_steps": [sid for sid, r in run.step_results.items()
                          if r.status.value == "skipped"],
    }


def workflow_stats(runs):
    runs = list(runs)
    statuses = Counter(r.status.value for r in runs)
    total = len(runs)
    durations = [r.duration_ms for r in runs]
    return {
        "total_runs": total,
        "statuses": dict(statuses),
        "success_rate": round(statuses.get("succeeded", 0) / total, 4) if total else 0.0,
        "failure_rate": round(statuses.get("failed", 0) / total, 4) if total else 0.0,
        "avg_duration_ms": round(sum(durations) / total, 3) if total else 0.0,
        "max_duration_ms": max(durations) if durations else 0.0,
        "min_duration_ms": min(durations) if durations else 0.0,
    }


def slowest_steps(run, limit=5):
    ordered = sorted(run.step_results.values(), key=lambda r: r.duration_ms, reverse=True)
    return [{"step": r.step_id, "duration_ms": r.duration_ms,
             "status": r.status.value} for r in ordered[:limit]]


def render_text(run):
    summary = summarize_run(run)
    lines = [
        f"Run {summary['run_id']}  workflow={summary['workflow']}  "
        f"status={summary['status']}  duration={summary['duration_ms']}ms",
    ]
    for sid, result in run.step_results.items():
        line = f"  [{result.status.value:>9}] {sid} attempts={result.attempts}"
        if result.error:
            line += f" error={result.error}"
        elif result.output is not None:
            line += f" output={result.output!r}"
        lines.append(line)
    if summary["error"]:
        lines.append(f"Error: {summary['error']}")
    return "\n".join(lines)


def render_markdown(run):
    summary = summarize_run(run)
    lines = [
        f"# Run report: {summary['workflow']}",
        "",
        f"- Run: `{summary['run_id']}`",
        f"- Status: **{summary['status']}**",
        f"- Duration: {summary['duration_ms']} ms",
        "",
        "| Step | Status | Attempts | Duration (ms) | Output / Error |",
        "|---|---|---|---|---|",
    ]
    for sid, r in run.step_results.items():
        detail = r.error if r.error else ("" if r.output is None else repr(r.output))
        detail = str(detail).replace("|", "\\|")
        lines.append(f"| {sid} | {r.status.value} | {r.attempts} | "
                     f"{r.duration_ms} | {detail} |")
    return "\n".join(lines) + "\n"


def render_json(run, indent=2):
    return json.dumps(run_to_dict(run), indent=indent, default=str)


def render_stats_text(stats):
    return (f"runs={stats['total_runs']} success_rate={stats['success_rate']} "
            f"failure_rate={stats['failure_rate']} "
            f"avg_duration_ms={stats['avg_duration_ms']} statuses={stats['statuses']}")
