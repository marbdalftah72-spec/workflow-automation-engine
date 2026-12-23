# Validation Guide

This guide complements the README and existing documentation for **Workflow Automation Engine** (defining, validating, scheduling and running multi-step automation workflows). It records checks that keep changes safe and test scenarios worth adding next.

## Validation checklist

- Validate graphs for cycles, unreachable steps and missing required inputs before execution.
- Test a failing step mid-workflow against the documented failure policy.
- Use a fake clock for scheduler tests; variable substitution must never execute injected expressions.

## Suggested test additions

- End-to-end workflow with branching, retry and reporting.
- Save/reload a workflow and assert identical structure.

## Running the existing tests

From the repository root, run the project's documented test command. For `unittest`-style suites:

```bash
python -m unittest discover -s tests -v
```

If `pytest` is available, `python -m pytest -q` runs the same suite. A change is ready when the full suite passes and new behaviour ships with a test that fails without the change.

## Contribution notes

- Keep examples synthetic and self-contained; do not commit real personal data, credentials or private documents.
- Prefer small, focused commits stating the behaviour changed.
- Update README/API documentation in the same change whenever public behaviour changes.
