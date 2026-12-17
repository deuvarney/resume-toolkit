# Changelog

All packages share one version (see VERSIONING.md).

## Unreleased

- **`backend_focus` scorer:** a few points off jobs that are mainly or only backend
  (−6 for a backend title with almost no frontend in the posting, −3 for a backend
  title with some frontend or a neutral title on an all-backend posting; mixed
  roles and full-stack / frontend titles are untouched). Patterns and points are
  settings (`[plugins.backend_focus]`); add `backend_focus` to a profile's scorers
  to use it.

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
