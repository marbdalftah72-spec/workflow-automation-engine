# Workflow Automation Engine

A runnable workflow automation platform in **pure Python
(standard library only)** — define multi-step workflows as data, validate
them, run them with dependencies, conditions, retries and templating,
schedule them, trigger them from webhooks/events, persist everything,
and inspect runs through reporting, a CLI, and an HTTP API.

Think of the core of tools like Airflow / n8n / Zapier, distilled into a
clean, dependency-free codebase you can read end to end.

## Features

- **Workflow definitions** as Python objects or JSON: steps, dependencies,
  variables, tags, versioning, enable/disable.
- **DAG execution** — topological ordering, parallel layers, cycle
  detection, ancestor/descendant queries.
- **Conditions** — safe condition expressions (`n > 3 and flag == true`,
  `'x' in tags`, `len(items) >= 2`) parsed with `ast`, never `eval`.
- **Templating** — `{{ name }}`, `{{ user.role }}`,
  `{{ steps.greet.output }}`; a lone template preserves native types.
- **Retries** with exponential backoff, per-step `on_failure`
  (`fail` / `continue` → partial runs), and condition-based skipping.
- **21 built-in actions** (echo, concat, upper/lower, add, multiply,
  filter/map/sort lists, JSON parse/stringify, hashing, assertions,
  flaky/fail for testing, …) plus a registry for your own handlers.
- **Scheduling** — interval jobs and a 5-field cron matcher
  (`*/15`, `1-3,10`, weekday names by number, Sunday as 0 or 7).
- **Triggers** — manual, interval, webhook (path + payload condition),
  and named events, dispatched through a trigger manager.
- **Persistence** — in-memory and atomic JSON-file stores behind one
  interface; workflows and full run records survive restarts.
- **Reporting & metrics** — run summaries, success/failure rates,
  slowest steps, text / Markdown / JSON renderers, live counters.
- **Events** — a synchronous event bus (`run.started`, `step.succeeded`,
  `step.failed`, `step.skipped`, `run.finished`, wildcard subscribers).
- **CLI** and an **HTTP API** (stdlib WSGI) over the same service layer.
- **Validation** that collects every problem at once: duplicate ids,
  unknown actions/dependencies, cycles, bad conditions, retry ranges.

## Quick start

No installation or dependencies needed (Python 3.10+):

```bash
cd project78-workflow-automation-engine

# generate, validate, plan, and run the example workflow
python3 -m workflow_engine example example_workflow.json
python3 -m workflow_engine validate example_workflow.json
python3 -m workflow_engine plan example_workflow.json
python3 -m workflow_engine run example_workflow.json --input name=World
python3 -m workflow_engine list
python3 -m workflow_engine runs
python3 -m workflow_engine actions

# serve the HTTP API
python3 -m workflow_engine serve --port 8000
curl localhost:8000/health
curl -X POST localhost:8000/workflows -d @example_workflow.json
```

## Python API

```python
from workflow_engine import Step, Workflow, WorkflowEngine

workflow = Workflow(
    name="daily-report",
    variables={"greeting": "Hello"},
    steps=[
        Step(id="greet", action="concat",
             params={"parts": ["{{ greeting }}", " ", "{{ name }}", "!"]}),
        Step(id="shout", action="upper",
             params={"value": "{{ steps.greet.output }}"},
             depends_on=["greet"]),
        Step(id="bonus", action="add", params={"values": [10, 5]},
             depends_on=["greet"], condition="vip == true", retries=2),
    ],
)

engine = WorkflowEngine()

@engine.register("double")
def double(params, context):
    return params["value"] * 2

run = engine.run(workflow, inputs={"name": "World", "vip": True})
print(run.status)          # RunStatus.SUCCEEDED
print(run.outputs())       # {'greet': 'Hello World!', 'shout': 'HELLO WORLD!', 'bonus': 15}
```

## Workflow JSON format

```json
{
  "name": "daily-report",
  "description": "Build a greeting and summarize.",
  "variables": {"greeting": "Hello"},
  "tags": ["example"],
  "steps": [
    {"id": "greet", "action": "concat",
     "params": {"parts": ["{{ greeting }}", " ", "{{ name }}", "!"]}},
    {"id": "shout", "action": "upper",
     "params": {"value": "{{ steps.greet.output }}"}, "depends_on": ["greet"]}
  ]
}
```

See `examples/example_workflow.json` for a fuller definition.

## HTTP API

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | service status |
| GET | `/actions` | built-in/custom actions |
| GET / POST | `/workflows` | list / create workflows |
| GET / PUT / DELETE | `/workflows/<id>` | fetch / update / delete |
| POST | `/workflows/<id>/run` | run with `{"inputs": {...}}` |
| POST | `/workflows/<id>/plan` | dry-run execution plan |
| GET | `/runs`, `/runs/<id>` | run history |
| GET | `/metrics`, `/stats` | counters and aggregates |

## Project layout

```
workflow_engine/
  models.py        Workflow / Step / RunRecord / StepResult
  errors.py        exception hierarchy
  validation.py    definition validation (collects all errors)
  graph.py         topological sort, layers, cycles, ancestors
  conditions.py    safe condition expression evaluator
  variables.py     {{ }} templating and variable scopes
  registry.py      named task-handler registry
  actions.py       21 built-in handlers
  retry.py         retry policy + exponential backoff
  engine.py        the executor (order, conditions, retries, events)
  scheduler.py     interval jobs + 5-field cron matcher
  triggers.py      manual / interval / webhook / event triggers
  persistence.py   in-memory + atomic JSON stores
  serialization.py workflow/run <-> dict/JSON
  reporting.py     summaries, stats, text/Markdown/JSON reports
  metrics.py       run/step/action counters
  events.py        synchronous event bus
  api.py           service layer + WSGI HTTP app
  cli.py           command-line interface
tests/             unittest suite (60+ tests)
docs/              architecture, usage guide, API reference, examples
examples/          sample workflow JSON
```

## Running the tests

```bash
python3 -m unittest discover -s tests -v
```

## Documentation

- [Architecture](docs/architecture.md)
- [Usage guide](docs/usage.md)
- [API reference](docs/api-reference.md)
- [Examples](docs/examples.md)

## License

MIT — see [LICENSE](LICENSE).

## Author

Ammar, AI Engineer.

---

## 🖼️ Project Snapshot

![Workflow Automation Engine cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Workflow%20Automation&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Workflow Automation Engine repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=workflow-automation-engine&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
