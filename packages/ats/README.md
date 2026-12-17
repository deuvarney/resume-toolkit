# rtk-ats

A small library of clients for public job-board feeds: Greenhouse, Ashby and
Lever. It's used by `rtk-source-boards` (to list jobs) and `rtk-apply` (to read a
job's application form). It has no plugins or commands of its own.

The client paces its requests (1.5–3 s by default, never under 1 s), caps them
per run, identifies itself, stops on HTTP 429/503, and caches every response so
reruns cost nothing.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-ats` 0.0.1 · import `rtk_ats` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/ats`

<!-- end generated -->
