# Architecture

## Overview

The engine is layered so each subsystem can be used (and tested) alone:

```
CLI ──┐
      ├──> WorkflowService (api.py) ──> WorkflowEngine (engine.py)
HTTP ─┘            │                          │
                   v                          ├── registry/actions
              Store (persistence.py)          ├── graph (ordering)
                                              ├── conditions/variables
Scheduler ──> engine.run(...)                 ├── retry
Triggers  ──> engine.run(...)                 ├── events / metrics
Reporting <── RunRecord                       └── store (run records)
```

## Core concepts

- **Workflow** (`models.Workflow`): a named, versioned list of steps with
  default variables and tags.
- **Step** (`models.Step`): one action invocation with templated params,
  `depends_on`, an optional condition, retry settings, and an
  `on_failure` policy (`fail` stops the run, `continue` yields a
  *partial* run).
- **RunRecord / StepResult**: the full outcome of an execution — status,
  outputs, errors, attempts, and timings per step.

## Execution semantics

1. The workflow is validated; *all* problems are reported at once.
2. Steps run in topological order (declaration order breaks ties).
3. A step whose dependency **failed** is skipped; a dependency skipped
   by its condition does not block dependents.
4. Conditions are evaluated against the run context (variables + inputs
   + `steps.<id>.output/status`). A false condition skips the step.
5. Params are template-rendered just before the handler runs, so they
   can reference earlier outputs.
6. Handlers are plain callables `handler(params, context) -> output`.
   Failures are retried per the step's retry policy with exponential
   backoff; the final failure is recorded, not raised.
7. Lifecycle events are published and metrics recorded; the run is
   persisted when a store is attached.

## Safety

Conditions use an `ast`-based evaluator with a whitelist of node types
and functions (`len`, `abs`, `min`, `max`, `lower`, `upper`, casts).
There is no `eval`, no attribute access to dunder members through
templates beyond plain dict/object lookup, and no filesystem or network
access in built-in actions.

## Persistence

`InMemoryStore` and `JsonStore` share one interface. The JSON store
keeps workflows and runs in a single document written atomically
(temp file + `os.replace`), so a crash cannot corrupt the store.
Workflows can be fetched by id or by name.

## Scheduling and triggers

`Scheduler` holds interval and cron jobs; `tick(engine, store)` runs
whatever is due. The cron matcher supports `*`, `*/n`, ranges, lists,
and Sunday as both 0 and 7. `TriggerManager.dispatch(event, ...)`
fires manual/interval/webhook/event triggers; webhook triggers match
on path and an optional payload condition, and merge the payload into
the run inputs.

## Extending

- Register custom actions on the engine or a `TaskRegistry`.
- Implement the store interface for another backend.
- Subscribe to the event bus for logging/alerting integrations.
- Wrap `WorkflowService` in any web framework, or use the bundled
  stdlib WSGI app directly.
