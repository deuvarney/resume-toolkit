# resume-toolkit

Tailor resumes and cover letters, render them to one-page PDFs, and find jobs
worth applying to. A monorepo of small packages: a core that defines the plugin
contracts, two engines (the job watcher and the document renderer), and
plugins you can add, remove and combine per run.

## Start

```
uv sync                       # installs every package into .venv
uv run toolkit init           # copies the samples into user/ (never overwrites)
uv run toolkit check          # validates user/toolkit.toml
uv run pytest -m "not baseline"
```

Then edit `user/` (it describes a fictional user until you do). Everything
about you lives there and never in git; see `examples/README.md` for each file.

## Use

Two ways, on the same files: **pages only** (static pages you open from disk, nothing running) or
**with the local server**, which connects your files in any browser and adds buttons for the commands
([packages/server](packages/server/README.md)). What it does, feature by feature:
[Features](docs/using-the-pages.md).

```
uv run toolkit-server                     # the pages plus a Toolkit tab, on this machine only
scripts/jobwatch.sh                       # job watcher, default profile (opens the results page)
scripts/jobwatch.sh --profile boards      # another combination of plugins
uv run resume-render user/tailored/Acme/Resume_Acme.txt   # .html .pdf .png .md, plus the resume checker
uv run resume-lint user/tailored/Acme/Resume_Acme.txt     # checker only
uv run toolkit plugins                    # what's installed
```

## Backing up your home folder

Everything about you lives in one git-ignored folder: `user/`, or wherever `RESUME_TOOLKIT_HOME` points. It holds
your settings, application log, saved jobs, notes, answers and documents. It exists only on your machine. The dated
`.bak-` copies the pages make protect you from a bad save, not from losing the disk or deleting the folder.

Keep a second copy in whichever way suits you:

- **Your system's backup** (Time Machine, File History): nothing to set up if it already covers the folder.
- **A synced folder:** move the folder there and point `RESUME_TOOLKIT_HOME` at it. It holds personal details and
  pay expectations, so choose a service you trust with them.
- **A private git repository** of the folder, for history. Keep it private.

To move to another machine, copy the folder, set `RESUME_TOOLKIT_HOME` if it isn't `user/`, and run
`uv run toolkit check`.

## Layout

```
packages/
  core/            rtk-core: plugin API, registry, config + profiles, paths, migrations, `toolkit`
  jobwatch/        rtk-jobwatch: the job watcher engine (`jobwatch`)
  documents/       rtk-documents: the document engine (`resume-render`, `resume-lint`), Markdown copy, resume checker
  source-kit/      library: building blocks for job sources (polite HTTP, shared job format)
  source-boards/   source: company boards on Greenhouse, Ashby, Lever
  source-remotive/ source: Remotive (public API)
  source-remoteok/ source: Remote OK (public API)
  source-himalayas/ source: Himalayas (public API)
  source-jobicy/   source: Jobicy (public API)
  ats/             library: public job-board feed clients
  checks/          checks: title, US location, required stack
  eligibility/     check: hireable from your home states (`eligibility`)
  scoring/         scorers: salary, skills, level, remote, freshness, warnings, past applications
  signals/         scorer: company ratings, layoffs, research links (`company-signals`)
  outputs/         outputs: live results page, Markdown report
  format-classic/  formats: the classic one-page resume and cover letter
  render-chrome/   renderers: PDF and PNG via headless Chrome
  render-docx/     renderer: Word (.docx)
  apply/           application helper (`ats fetch`, `harvest`, `catalog`)
  server/          optional local server for the pages and commands (`toolkit-server`)
docs/              guides (writing a job source)
examples/          a fictional user's version of every input (copied by `toolkit init`), source template
tests/             repo-level tests: baselines on your data, privacy guard, samples
user/              YOUR data (git-ignored): config, resumes, facts, job results
```

Each package has its own `README.md`, `pyproject.toml`, `src/` and `tests/`, and
depends on `rtk-core` plus what it needs (only `render-docx` pulls in a third-party
library). A README's reference part (plugins, settings and defaults, commands) is
generated from the code: `uv run toolkit readmes`; a test fails when it's stale.

## Plugins

A plugin is a class registered under the `rtk.plugins` entry point group:

```toml
[project.entry-points."rtk.plugins"]
"source.mysite" = "my_package:MySite"
```

Kinds: `source`, `check`, `scorer`, `output` (job watcher), `format`,
`renderer`, `linter` (documents). The interfaces are in
`packages/core/src/rtk_core/api.py`. A profile in `user/toolkit.toml` picks
which ones run; `[plugins.<name>]` holds each one's settings.

To add one: make a package under `packages/`, subclass the base for its kind,
register it, `uv sync`, add it to a profile. `uv run toolkit check` validates it.

**Job sources** have a guide of their own, covering the interface, the shared
filters (`[jobwatch.filters]`), site terms, pacing, testing with
`rtk_core.testing.check_source`, and versioning:
[docs/writing-a-source.md](docs/writing-a-source.md). A copyable working
template is in [examples/source-template/](examples/source-template/); it loads
from outside the repo through `[toolkit] plugin_dirs`.

## Everyday commands

`make` lists them. The main ones:

```
make check      # lint, format check, types, READMEs, all tests (before a commit)
make fix        # auto-fix lint findings and format
make test-fast  # quick tests (no baselines, no Chrome)
make cov        # coverage report
make audit      # known vulnerabilities in locked dependencies
make hooks      # turn on the pre-commit hook (privacy guard, lint, types, fast tests)
```

Tools: **ruff** (lint + format), **mypy** (types; the plugin contracts in
`rtk_core.api` must be fully annotated), **pytest** + **pytest-cov**,
**pip-audit**. Settings for all of them are in the root `pyproject.toml`;
`.editorconfig` and `.vscode/` set up editors to match.

## On GitHub

Nothing private can reach GitHub (`user/` and `CLAUDE.local.md` are ignored, and
the pre-commit hook runs the privacy guard). Once the repo is pushed:

- `.github/workflows/ci.yml` runs `make ci` and `make audit` on every push and PR.
- `.github/dependabot.yml` opens monthly update PRs for Python dependencies and actions.
- Turn on branch protection for `main` (Settings → Branches → Add rule): require
  the `ci / check` status to pass, and require a pull request before merging if
  you want every change to go through CI first.

## Versions

See `VERSIONING.md`: lockstep package versions, a plugin API number the
registry enforces, and a config version with migrations (`toolkit migrate`).
