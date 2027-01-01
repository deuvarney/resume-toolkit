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

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run jobwatch --profiles` | The sample's profiles; `default` is marked | manual |
| 2 | `uv run jobwatch --profile feeds --dry-run --max-jobs 5 --no-open` | It ends "0 errors" and writes `jobs/dry-run.md`; `seen.json` is not written by a dry run | `engine::dry_run_saves_no_state` |
| 3 | `uv run jobwatch --profile feeds --max-jobs 5 --no-open` | "run N done … 0 errors"; `jobs/index.html`, a day file and saved postings in `jobs/postings/` | partly: `engine::normal_run` |
| 4 | Run the same command again | Jobs already listed are not added twice | `engine::second_run_skips_jobs_seen_today` |
| 5 | Start a run and press Ctrl-C while it checks job pages | It stops; jobs already checked are in the results | `engine::ctrl_c_keeps_checked_jobs` |
| 6 | Start a second run while one is going | It refuses: a run is already in progress | manual |
| 7 | `uv run jobwatch --rebuild --no-open` | "rebuilt <day>: N matches …", with no requests | `engine::cli_startup_line_and_rebuild` |
| 8 | `uv run jobwatch --no-open` (the sample's made-up company boards) | "board not found" is reported, counted as an error and logged in `jobs/logs/errors.log` | `boards::pages_map_jobs_and_report_missing_boards`, `engine::listing_error_is_recorded_and_run_continues` |

### Run from the results page (server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Click **▶ Run…** | A panel with Profile, Posted within, Listing pages per source, New jobs per source, the sources and Test run | `server::prepare_and_run_open_on_the_results_page` |
| 2 | Pick the `feeds` profile, set New jobs per source to 5, click **▶ Run job watcher** (demo: **Run job watcher**) | A running state, and cards appear while it runs | `server::a_run_shows_on_the_button_and_the_results_page_fills_in`, `viewer_demo::run_picker_replays_a_run_through_the_live_banner` |
| 3 | Server: close the log, then open it again | The log is still there | partly: `server::a_run_shows_on_the_button_and_the_results_page_fills_in` |
| 4 | While it runs, try to start another | It can't be started | `server::a_command_runs_once_at_a_time_and_reports_its_output` |
| 5 | Server: run again and click **Stop** | It stops and keeps what was checked | `server::stop_interrupts_the_command_as_ctrl_c_would` |
| 6 | When a run finishes | The banner counts new matches apart from new rejected jobs and agrees with the pills; **Show the new results** loads them | `editor_controls::the_run_banner_counts_matches_apart_from_rejected_jobs` |

## Not covered by the automated tests

- The real sites: the source tests use saved responses. The `feeds` run above is the only live check.
- Rate limiting (429/503 backoff) against a real site. Never provoke it on purpose.

[What it does](../features/job-watcher.md) · [All testing guides](../new-version-testing.md)
