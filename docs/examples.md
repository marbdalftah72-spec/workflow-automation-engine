# Examples

## 1. Example workflow (bundled)

```bash
python3 -m workflow_engine run examples/example_workflow.json --input name=World
```

```
Run run_…  workflow=daily-report  status=succeeded  duration=…ms
  [succeeded] greet attempts=1 output='Hello World!'
  [succeeded] shout attempts=1 output='HELLO WORLD!'
  [succeeded] total attempts=1 output=6
  [succeeded] summary attempts=1 output={'level': 'info', 'message': 'HELLO WORLD! total=6'}
```

Add `--format markdown` or `--format json` for other report shapes.

## 2. Conditional branching

```json
{
  "name": "order-flow",
  "steps": [
    {"id": "check", "action": "echo", "params": {"value": "{{ total }}"}},
    {"id": "big", "action": "log", "params": {"message": "large order"},
     "depends_on": ["check"], "condition": "total >= 1000"},
    {"id": "small", "action": "log", "params": {"message": "standard order"},
     "depends_on": ["check"], "condition": "total < 1000"}
  ]
}
```

```bash
python3 -m workflow_engine run order-flow.json --input total=2500
```

## 3. Retries and partial failure

```python
from workflow_engine import Step, Workflow, WorkflowEngine

wf = Workflow(name="resilient", steps=[
    Step(id="unstable", action="flaky",
         params={"fail_times": 2, "value": "recovered"}, retries=3),
    Step(id="optional", action="fail", on_failure="continue"),
    Step(id="final", action="echo", params={"value": "done"},
         depends_on=["unstable"]),
])
run = WorkflowEngine().run(wf)
print(run.status)                 # partial (optional step failed)
print(run.step_results["unstable"].attempts)   # 3
```

## 4. Scheduling + persistence

```python
from workflow_engine import (JsonStore, ScheduledJob, Scheduler,
                             WorkflowEngine, WorkflowService)

store = JsonStore("workflow_store.json")
service = WorkflowService(store=store)
created = service.create_workflow({...})
scheduler = Scheduler()
scheduler.add(ScheduledJob(workflow_id=created["id"], cron="0 9 * * 1-5"))
# in a loop / cron of your own:
scheduler.tick(service.engine, store)
print(service.stats())            # success rate, avg duration, …
```

## 5. HTTP end-to-end

```bash
python3 -m workflow_engine serve --port 8000 &
curl -s -X POST localhost:8000/workflows -d @examples/example_workflow.json
curl -s localhost:8000/workflows
curl -s -X POST localhost:8000/workflows/<id>/run \
  -d '{"inputs": {"name": "World"}}'
curl -s localhost:8000/metrics
```

## 6. Events for alerting

```python
engine = WorkflowEngine()
engine.events.subscribe("step.failed",
                        lambda e: print("ALERT", e.payload))
engine.events.subscribe("*", lambda e: print(e.type, e.payload))
```
