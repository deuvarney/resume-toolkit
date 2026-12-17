# rtk-jobwatch

The job watcher engine. It runs one profile from `user/toolkit.toml`:
lists jobs with its sources, sorts them with its checks, scores them with its
scorers, and shows them with its outputs.

Everything between the plugins lives here: dedupe by job ID (`seen.json`), the
day's merged state (several runs a day add to the same page), saved postings,
the live progress the results page shows, keeping what was checked on Ctrl-C or
a crash, and the run lock. The engine never contacts a website itself; only
source plugins do.

Run it with `scripts/jobwatch.sh` (same as `uv run jobwatch`); `--help` lists the options.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-jobwatch` 0.0.1 · import `rtk_jobwatch` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/jobwatch`

### Commands

- `uv run jobwatch`: Run the job watcher with a profile from user/toolkit.toml (see --help).

<!-- end generated -->
