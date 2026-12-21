# Changelog

## 0.1.0 — 2026-12-20

- Initial release of serve the HTTP API
python3 -m workflow_engine serve --port 8000
curl localhost:8000/health
curl -X POST localhost:8000/workflows -d @example_workflow.json
```: source, tests, docs and examples (Python standard library only).
