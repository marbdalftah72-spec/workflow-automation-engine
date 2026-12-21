# API reference

## Python API

### Models (`workflow_engine.models`)

- `Workflow(name, steps=[], id=auto, description="", variables={},
  tags=[], enabled=True, version=1)` — `get_step`, `add_step`,
  `remove_step`, `step_ids`, `touch`.
- `Step(id, action, name="", params={}, depends_on=[], retries=0,
  retry_delay=0.0, condition=None, on_failure="fail",
  timeout_seconds=None)`.
- `RunRecord` — `status` (`RunStatus`), `step_results`, `outputs()`,
  `counts()`, `duration_ms`, `succeeded`, `error`, `trigger`.
- `StepResult` — `status` (`StepStatus`), `output`, `error`,
  `attempts`, `duration_ms`, `succeeded`.

### Engine (`workflow_engine.engine.WorkflowEngine`)

- `WorkflowEngine(registry=None, store=None, event_bus=None, metrics=None)`
- `run(workflow, inputs=None, trigger="manual") -> RunRecord`
- `plan(workflow) -> list[list[step_id]]` (parallel layers)
- `dry_run(workflow, inputs=None) -> dict`
- `register(name, handler=None, description="")` — decorator-friendly.

### Service (`workflow_engine.api.WorkflowService`)

`health()`, `list_actions()`, `create_workflow(data)`,
`get_workflow(id)`, `list_workflows(tag=None)`,
`update_workflow(id, data)`, `delete_workflow(id)`,
`plan_workflow(id, inputs=None)`, `run_workflow(id, inputs=None)`,
`get_run(id)`, `list_runs(workflow_id=None, limit=100)`,
`run_summary(id)`, `metrics()`, `stats(workflow_id=None)`.
All return plain JSON-friendly dicts/lists.

### Stores (`workflow_engine.persistence`)

`InMemoryStore` and `JsonStore(path)`:
`save_workflow`, `get_workflow` (by id or name), `list_workflows(tag)`,
`delete_workflow`, `save_run`, `get_run`, `list_runs(workflow_id, limit)`.

### Scheduling & triggers

- `ScheduledJob(workflow_id, interval_seconds=None, cron=None, inputs={},
  enabled=True)` — `is_due(now=None)`, `mark_run(now=None)`.
- `Scheduler` — `add`, `remove`, `due_jobs`, `tick(engine, store)`,
  `describe`.
- `cron_matches(expression, datetime)`, `parse_cron_field(text, low, high)`.
- Triggers: `ManualTrigger`, `IntervalTrigger`, `WebhookTrigger`
  (`path`, `condition`), `EventTrigger`; `TriggerManager.add/dispatch/describe`.

### Reporting & metrics

`summarize_run(run)`, `workflow_stats(runs)`, `slowest_steps(run, limit)`,
`render_text(run)`, `render_markdown(run)`, `render_json(run)`,
`MetricsCollector.record_run/snapshot/reset`.

### Serialization

`workflow_to_dict/from_dict`, `step_to_dict/from_dict`,
`run_to_dict/from_dict`, `dumps_workflow`, `loads_workflow`.

### Errors

`WorkflowError` base; `ValidationError` (with `.errors` list),
`ExecutionError`, `NotFoundError`, `CycleError`, `ConditionError`,
`TemplateError`, `PersistenceError`, `RegistryError`.

### Built-in actions

`echo`, `noop`, `log`, `set_variable`, `upper`, `lower`, `concat`,
`add`, `multiply`, `count`, `filter_list`, `map_field`, `sort_list`,
`delay` (capped 5s), `fail`, `flaky`, `assert_equal`, `json_parse`,
`json_stringify`, `hash_value`, `merge_dicts`.
Run `python3 -m workflow_engine actions` for descriptions.

## HTTP API (WSGI)

`make_wsgi_app(service=None)` returns a WSGI callable;
`python3 -m workflow_engine serve` runs it with `wsgiref`.

| Method | Route | Body / response |
|---|---|---|
| GET | `/health` | `{"status": "ok", ...}` |
| GET | `/actions` | `{"actions": [{name, description}]}` |
| GET | `/workflows` | `{"workflows": [...]}` |
| POST | `/workflows` | workflow definition → 201 + definition |
| GET | `/workflows/<id>` | definition |
| PUT | `/workflows/<id>` | definition → updated (version + 1) |
| DELETE | `/workflows/<id>` | `{"deleted": id}` |
| POST | `/workflows/<id>/run` | `{"inputs": {...}}` → run record |
| POST | `/workflows/<id>/plan` | dry-run plan |
| GET | `/runs` | `{"runs": [...]}` |
| GET | `/runs/<id>` | run record |
| GET | `/metrics` / `/stats` | counters / aggregates |

Errors: `404 {"error": ...}` for unknown ids/routes,
`400 {"error": ...}` for validation problems and bad JSON.
