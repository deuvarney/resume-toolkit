# Job watcher and sources

Finding jobs: the command line, profiles, sources, checks, saved results, and starting a run from a page.

**Code:** `packages/jobwatch/`, `packages/checks/`, `packages/source-*/`, `packages/server/` (runs)

## Automated

```
uv run pytest packages/jobwatch/tests packages/checks/tests packages/source-boards/tests packages/source-himalayas/tests packages/source-jobicy/tests packages/source-remoteok/tests packages/source-remotive/tests packages/outputs/tests/test_viewer_retry.py packages/outputs/tests/test_viewer_errors.py
```

## Manual

Use a sample home ([setup](setup.md)). The public feeds limit how often they may be asked (Remotive: a few times a day), so don't run `feeds` in a loop.

### Command line

| # | Do this | Expected result |
|---|---|---|
| 1 | `uv run jobwatch --profiles` | The sample's profiles; `default` is marked |
| 2 | `uv run jobwatch --profile feeds --dry-run --max-jobs 5 --no-open` | It ends "0 errors" and writes `jobs/dry-run.md`; `seen.json` is not written by a dry run |
| 3 | `uv run jobwatch --profile feeds --max-jobs 5 --no-open` | "run N done … 0 errors"; `jobs/index.html`, a day file and saved postings in `jobs/postings/` |
| 4 | Run the same command again | Jobs already listed are not added twice |
| 5 | Start a run and press Ctrl-C while it checks job pages | It stops; jobs already checked are in the results |
| 6 | Start a second run while one is going | It refuses: a run is already in progress |
| 7 | `uv run jobwatch --rebuild --no-open` | "rebuilt <day>: N matches …", with no requests |
| 8 | `uv run jobwatch --no-open` (the sample's made-up company boards) | "board not found" is reported, counted as an error and logged in `jobs/logs/errors.log` |

### Run from the results page (server, demo)

| # | Do this | Expected result |
|---|---|---|
| 1 | Click **▶ Run…** | A panel with Profile, Posted within, Listing pages per source, New jobs per source, the sources and Test run |
| 2 | Pick the `feeds` profile, set New jobs per source to 5, click **▶ Run job watcher** (demo: **Run job watcher**) | A running state, and cards appear while it runs |
| 3 | Server: close the log, then open it again | The log is still there |
| 4 | While it runs, try to start another | It can't be started |
| 5 | Server: run again and click **Stop** | It stops and keeps what was checked |
| 6 | When a run finishes | The banner counts new matches apart from new rejected jobs and agrees with the pills; **Show the new results** loads them |

## Not covered by the automated tests

- The real sites: the source tests use saved responses. The `feeds` run above is the only live check.
- Rate limiting (429/503 backoff) against a real site. Never provoke it on purpose.

[What it does](../features/job-watcher.md) · [All testing guides](../new-version-testing.md)
