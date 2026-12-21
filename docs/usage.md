# Usage guide

## Defining workflows in Python

```python
from workflow_engine import Step, Workflow, WorkflowEngine

wf = Workflow(name="etl", variables={"source": "orders"}, steps=[
    Step(id="load", action="echo", params={"value": [3, 1, 2]}),
    Step(id="sorted", action="sort_list",
         params={"value": "{{ steps.load.output }}"}, depends_on=["load"]),
    Step(id="total", action="count",
         params={"value": "{{ steps.sorted.output }}"}, depends_on=["sorted"]),
])
run = WorkflowEngine().run(wf)
print(run.outputs())   # {'load': [3, 1, 2], 'sorted': [1, 2, 3], 'total': 3}
```

## Conditions, retries, failure policy

```python
Step(id="notify", action="log", params={"message": "done"},
     condition="total > 100",          # skipped unless true
     retries=3, retry_delay=0.5,       # exponential backoff
     on_failure="continue")            # failure -> partial run, not failed
```

Condition syntax: comparisons, `and`/`or`/`not`, `in`/`not in`,
arithmetic (`+ - * / // %`), dotted names (`user.role`,
`steps.load.status`), list literals, and whitelisted functions
(`len`, `abs`, `min`, `max`, `lower`, `upper`, `int`, `str`, ...).
`true`/`false`/`null` are accepted alongside Python spellings.

## Templating

- `"Hello {{ name }}"` — string interpolation.
- `"{{ count }}"` — a lone template keeps the native type (int, list…).
- Templates work recursively inside dicts and lists in `params`.
- Context = workflow variables, overridden by run inputs, plus
  `steps.<id>.output` / `.status`, plus anything set by
  `set_variable` steps.

## Custom actions

```python
engine = WorkflowEngine()

@engine.register("fetch_report")
def fetch_report(params, context):
    return {"rows": 42, "source": params.get("source", "default")}
```

Handlers receive rendered params and the mutable run context; return
any JSON-friendly value. Raise an exception to fail the step.

## Persistence and the service layer

```python
from workflow_engine import JsonStore, WorkflowService

service = WorkflowService(store=JsonStore("workflow_store.json"))
created = service.create_workflow({...definition dict...})
result = service.run_workflow(created["id"], {"name": "World"})
print(service.stats(), service.metrics())
```

## Scheduling

```python
from workflow_engine import ScheduledJob, Scheduler

scheduler = Scheduler()
scheduler.add(ScheduledJob(workflow_id=wf.id, interval_seconds=3600))
scheduler.add(ScheduledJob(workflow_id=other.id, cron="30 9 * * 1"))  # Mon 09:30
runs = scheduler.tick(engine, store)   # call periodically
```

## Triggers / webhooks

```python
from workflow_engine import TriggerManager, WebhookTrigger

manager = TriggerManager()
manager.add(WebhookTrigger(wf.id, "/hooks/order",
                           condition="payload.total > 100"))
runs = manager.dispatch(
    {"path": "/hooks/order", "payload": {"total": 250, "msg": "big"}},
    engine, store)
```

## CLI reference

```
python3 -m workflow_engine [--store PATH] <command>

example [path]          write an example workflow JSON
validate <path>         validate a workflow file
plan <path>             print execution layers (dry run)
run <path> [--input k=v]... [--format text|json|markdown]
import <path>           import a workflow file into the store
list                    list stored workflows
show <id-or-name>       print a stored workflow as JSON
run-stored <id-or-name> [--input k=v]...
runs                    list recent runs
metrics                 metrics + aggregate stats
actions                 list available actions
serve [--host H] [--port P]
```

`--input` values are parsed as JSON when possible (`--input n=42`,
`--input flag=true`, `--input name=World`).
