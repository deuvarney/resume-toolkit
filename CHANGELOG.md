# Changelog

All packages share one version (see VERSIONING.md).

## Unreleased

- **`url` column in `applications.csv`** (optional, the posting's link). The
  `applied` scorer reads it and marks that exact posting (`applied.this_job`), so
  "applied to this job" is told apart from "applied to this company before". A link
  past the last column of an older six-column header is read too (#9).
- **`uv run applications`** checks the application log: extra spaces, dates in
  other formats, one spelling per status, exact and likely duplicate rows, cells
  that look garbled, values past the last column. It writes nothing without
  `--write` (which saves a backup first); likely duplicates merge only with
  `--merge`; garbled cells are only reported.

## 0.0.1

First versioned release: the toolkit as packages.

- **Monorepo of packages** under `packages/` (uv workspace): `rtk-core` plus two
  engines and 12 plugin/library packages. Replaces `scripts/*.py`; results are
  unchanged (baseline tests over every saved posting and score match exactly).
- **Plugins** for every swappable part: job sources (company boards; others can live in private local plugin folders),
  checks, scorers, outputs, document formats, renderers, linters. Registered as
  entry points; plugin API version 1, enforced by the registry.
- **One config**, `user/toolkit.toml` (config_version 1): run profiles plus
  per-plugin settings. `toolkit migrate` converts the old `jobwatch_rules.toml`.
  `toolkit init | check | plugins | version`.
- **Private data in one folder**, `user/` (or `RESUME_TOOLKIT_HOME`).
- **Local plugin folders** (`[toolkit] plugin_dirs`): load a plugin kept in its own
  (e.g. private) repo without adding it to this workspace or its lockfile.
- **MIT license.**
- **New:** company job-board source (Greenhouse, Ashby, Lever public feeds);
  the same job on two sources gets an "Also on" link; Word (.docx) renderer;
  the resume checker (structure, length budgets, wording, opening verbs, short
  tails) runs on every render; the Markdown copy of a resume is generated.
- **Tooling:** ruff (lint + format), mypy (plugin contracts fully typed), pytest-cov,
  pip-audit; `Makefile`; a pre-commit hook (privacy guard, lint, types, READMEs, fast
  tests); `.editorconfig` and VS Code settings; CI workflow and Dependabot for GitHub.
  Every package has a README with a generated reference section.

## Before 0.0.1 (unversioned)

- Single-script toolkit: job watcher, resume renderer, eligibility, company
  signals, application helper (`scripts/`).
