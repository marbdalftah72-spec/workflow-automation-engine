"""Command-line interface: python -m workflow_engine <command> ..."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .api import WorkflowService, serve
from .engine import WorkflowEngine
from .errors import WorkflowError
from .persistence import JsonStore
from .reporting import render_json, render_markdown, render_text
from .serialization import loads_workflow, workflow_to_dict

EXAMPLE = {
    "name": "daily-report",
    "description": "Build a greeting, count items, and summarize.",
    "variables": {"greeting": "Hello"},
    "tags": ["example"],
    "steps": [
        {"id": "greet", "action": "concat",
         "params": {"parts": ["{{ greeting }}", " ", "{{ name }}", "!"]}},
        {"id": "shout", "action": "upper",
         "params": {"value": "{{ steps.greet.output }}"}, "depends_on": ["greet"]},
        {"id": "total", "action": "add",
         "params": {"values": [1, 2, 3]}, "depends_on": ["greet"]},
        {"id": "summary", "action": "log",
         "params": {"message": "{{ steps.shout.output }} total={{ steps.total.output }}"},
         "depends_on": ["shout", "total"]},
    ],
}


def _service(store_path):
    store = JsonStore(store_path)
    return WorkflowService(store=store, engine=WorkflowEngine(store=store))


def _load_workflow_file(path):
    with open(path, encoding="utf-8") as fh:
        return loads_workflow(fh.read())


def build_parser():
    parser = argparse.ArgumentParser(prog="workflow-engine",
                                     description="Workflow Automation Engine")
    parser.add_argument("--store", default="workflow_store.json",
                        help="path to the JSON store file")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("example", help="write an example workflow JSON file")
    p.add_argument("path", nargs="?", default="example_workflow.json")

    p = sub.add_parser("validate", help="validate a workflow JSON file")
    p.add_argument("path")

    p = sub.add_parser("plan", help="show execution layers without running")
    p.add_argument("path")

    p = sub.add_parser("run", help="run a workflow JSON file")
    p.add_argument("path")
    p.add_argument("--input", action="append", default=[],
                   help="key=value input (repeatable); values parsed as JSON when possible")
    p.add_argument("--format", choices=["text", "json", "markdown"], default="text")

    p = sub.add_parser("import", help="import a workflow file into the store")
    p.add_argument("path")

    sub.add_parser("list", help="list workflows in the store")
    sub.add_parser("actions", help="list built-in actions")

    p = sub.add_parser("show", help="show a stored workflow")
    p.add_argument("workflow_id")

    p = sub.add_parser("run-stored", help="run a stored workflow by id or name")
    p.add_argument("workflow_id")
    p.add_argument("--input", action="append", default=[])

    sub.add_parser("runs", help="list recent runs in the store")
    sub.add_parser("metrics", help="show metrics for this process/store")

    p = sub.add_parser("serve", help="serve the HTTP API (WSGI, stdlib)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    return parser


def _parse_inputs(pairs):
    inputs = {}
    for pair in pairs:
        if "=" not in pair:
            raise WorkflowError(f"input must be key=value: {pair!r}")
        key, value = pair.split("=", 1)
        try:
            inputs[key] = json.loads(value)
        except ValueError:
            inputs[key] = value
    return inputs


def main(argv=None, out=None):
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        if args.command == "example":
            with open(args.path, "w", encoding="utf-8") as fh:
                json.dump(EXAMPLE, fh, indent=2)
            print(f"wrote {args.path}", file=out)
            return 0
        if args.command == "validate":
            workflow = _load_workflow_file(args.path)
            WorkflowEngine().plan(workflow)
            print(f"valid: {workflow.name} ({len(workflow.steps)} steps)", file=out)
            return 0
        if args.command == "plan":
            workflow = _load_workflow_file(args.path)
            print(json.dumps(WorkflowEngine().dry_run(workflow), indent=2), file=out)
            return 0
        if args.command == "run":
            workflow = _load_workflow_file(args.path)
            service = _service(args.store)
            service.store.save_workflow(workflow)
            run = service.engine.run(workflow, inputs=_parse_inputs(args.input),
                                     trigger="cli")
            render = {"text": render_text, "json": render_json,
                      "markdown": render_markdown}[args.format]
            print(render(run), file=out)
            return 0 if run.succeeded else 1
        if args.command == "actions":
            for action in WorkflowService().list_actions():
                print(f"{action['name']}: {action['description']}", file=out)
            return 0

        service = _service(args.store)
        if args.command == "import":
            workflow = _load_workflow_file(args.path)
            created = service.create_workflow(workflow_to_dict(workflow))
            print(f"imported {created['name']} id={created['id']}", file=out)
            return 0
        if args.command == "list":
            for wf in service.list_workflows():
                print(f"{wf['id']}  {wf['name']}  steps={len(wf['steps'])}", file=out)
            return 0
        if args.command == "show":
            print(json.dumps(service.get_workflow(args.workflow_id), indent=2), file=out)
            return 0
        if args.command == "run-stored":
            result = service.run_workflow(args.workflow_id,
                                          _parse_inputs(args.input), trigger="cli")
            print(json.dumps(result, indent=2, default=str), file=out)
            return 0 if result["status"] == "succeeded" else 1
        if args.command == "runs":
            for run in service.list_runs():
                print(f"{run['id']}  {run['workflow_name']}  {run['status']}", file=out)
            return 0
        if args.command == "metrics":
            print(json.dumps({"metrics": service.metrics(),
                              "stats": service.stats()}, indent=2), file=out)
            return 0
        if args.command == "serve":  # pragma: no cover - blocking server
            serve(args.host, args.port, service)
            return 0
    except (WorkflowError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
