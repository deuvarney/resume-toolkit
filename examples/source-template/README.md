# rtk-source-example (template)

A working job source for a made-up board, meant to be copied. The guide is
[docs/writing-a-source.md](../../docs/writing-a-source.md).

1. Copy this folder outside the repo (e.g. `~/Projects/rtk-source-myboard`), rename
   the package (`rtk_source_example` → `rtk_source_myboard`), the class, `name`
   and the entry point in `pyproject.toml`.
2. Check the board's terms and robots.txt; fill in `terms`.
3. Map the board's fields in `to_job`; keep the pacing floor and the request cap.
4. Point the toolkit at it: `[toolkit] plugin_dirs = ["~/Projects/rtk-source-myboard"]`,
   add its name to a profile's `sources`, then `uv run toolkit check`.
5. Test from the toolkit repo: `uv run pytest ~/Projects/rtk-source-myboard/tests`;
   try it live on a few jobs: `scripts/jobwatch.sh --sources myboard --max-jobs 5 --dry-run`.

Settings, in `[plugins.example_board]`:

| Setting | Default | What it does |
|---|---|---|
| `keywords` | `["software engineer"]` | searched when the run's filters have no keywords |
| `max_requests` | `10` | requests per run |
| `delay_seconds` | `[2.0, 4.0]` | pause between requests (floor 2 s) |
| `cache_hours` | `3` | reuse responses this long |
