# Changelog

All packages share one version (see VERSIONING.md).

## Unreleased

- **Results page: saved views** (#55): "Views" next to Filters saves the current
  filters, sort and grouping under a name (localStorage `jobwatch.views`); show,
  rename, reorder, delete, copy as a link, or open the page with one. A link with
  filters in it still wins, so old URLs work unchanged.
- **Results page: compare** (#56): pick 2–3 cards (⇄) and open them side by side:
  score and its reasons, stack found / lacking / dealbreakers, salary, workplace,
  location and its check, level, rating, layoffs, past applications, posted / found.
  Rows that differ are highlighted; missing values say "not given".
- **Results page: live-run alerts** (#57): opt-in (Filters → Live run alerts, score
  60–90). Each card at or above it that arrives during a live run alerts once: a
  silent browser notification when allowed, otherwise a message on the page and a
  count in the tab title. Nothing on reload; off by default.
- **Card tools on the results page** (#51–#54):
  - **Prepare application** (icon, `p`): copies `uv run ats fetch <url>` (the
    company's application page when the source gives one, else the posting), the
    saved posting path and a tailoring request. It only copies; nothing is fetched.
    Cards now carry `apply_url`; `Shift+O` opens it.
  - **Notes** (pencil, `n`): a line or two per job, shown under the title, found by
    the search box, listed in the Marked view ("With a note").
  - **Snooze a company** (moon menu on a card or in the Companies dialog): 2 weeks,
    1 month, 3 months or until turned off; its cards hide (scores unchanged) behind
    an "N hidden (snoozed)" switch; the Companies dialog lists snoozes with their
    end dates. Names match like the applied scorer (Inc/LLC/Corp ignored).
  - **Shortcuts:** `?` opens a list (also a toolbar button and in the Filters
    dialog); new `n`, `p`, `s` (interested), `Shift+O`.
  - **Export / Import** now carries marks, notes and snoozes (a `STORED` registry:
    one entry per kind); older marks-only exports still import.
- **Results page tests** (part of #23): `packages/outputs/tests/conftest.py` runs the
  real `viewer.html` in headless Chrome with made-up day data and a scripted
  interaction (`run_page` fixture; clipboard stubbed). Marked slow; skips without Chrome.
- **`applied` scorer: `applied_before_months`** (default 0 = any age, as before):
  only applications this recent cost `applied_before_penalty`; older ones still show
  the chip and say "+0 applied before (…; over N months ago)".
- **`backend_focus`: `backend_lean_title`, `backend_lean_posting`**: a title or
  posting that says the role leans backend ("Full Stack Engineer (Back End)", "a
  backend-focused full-stack role", "80/20 backend") gets `mainly_backend_penalty`
  even with a full-stack title or many frontend mentions; it never softens a bigger one.
  A "(Backend leaning)" full-stack title, previously exempt, now counts.
- **`labor_cert` check:** labels postings that read like a US green-card
  labor-certification (PERM) ad ("⚖ Likely / Possible green-card (PERM) ad" on the
  card, with what it matched; a line in the report). Weighted signals such as
  "in the job offered or related occupation", "(Company, Inc.; City, State):",
  "In the alternative, the employer will accept", #LI-DNI; thresholds and signals
  are settings. Never rejects a job. Works on older days' saved postings too.

- **Shared source filters** (#35): `[jobwatch.filters]` (`days`, `workplace`
  any/remote/fully_remote, `location`, `keywords`, `max_jobs`), overridden by a
  profile's `filters = {...}` and a source's own `filters` in `[plugins.<name>]`.
  Sources declare what they apply themselves (`Source.handles`); the engine applies
  `workplace` and `max_jobs` to every source. `toolkit check` validates them.
- **`--max-jobs N`** (#36): open at most N new jobs per source; the rest wait for a
  later run (not marked seen). **`rtk_core.testing.check_source`**: the contract
  every source's tests call. Sources state the terms they follow (`Source.terms`,
  shown by `toolkit plugins`).
- **New sources, one package per site** (#39–#41): `rtk-source-remotive`,
  `rtk-source-remoteok`, `rtk-source-himalayas`, public remote-job APIs used within
  their terms (attribution links, pacing floors, Himalayas' Apply link unchanged).
  A `feeds` profile in the sample config.
- **`rtk-source-jobicy`**: Jobicy's public API (no key, last 7 days), crediting
  and linking Jobicy as its terms ask.
- **`max_jobs` shared across a source's boards** (job field `group`), and repost
  fingerprints backfilled once from saved postings.
- **`rtk-source-kit`**: what sources share (polite HTTP, the description format,
  US / workplace / salary readers, a `FeedSource` base). `boards` and the template
  use it; `rtk_source_boards.description_lines` / `is_us` still import.
- **Identical descriptions** (#37): cards with word-for-word the same saved text get
  a "≡ Same text ×N" chip (same source) or an "Also on" link (another source, even
  with a different title); a new job ID whose text matches a job shown on an
  earlier day gets "↺ Reposted (first shown <day>)". Nothing is hidden; dedupe
  stays by job ID. `seen.json` gains `texts` (fingerprints, forgotten with the IDs).
- **Writing a source** (#38): `docs/writing-a-source.md` and a working template in
  `examples/source-template/` that loads through `plugin_dirs`; VERSIONING.md says
  how outside plugins are versioned.
- **`backend_focus`** now also catches postings that say they're hiring a backend
  engineer under a neutral or full-stack title, and counts a list of frontend tools
  (a "Frontend: React, ..." line, the top-skills tags) as one mention.

- **`backend_focus` scorer:** a few points off jobs that are mainly or only backend
  (−6 for a backend title with almost no frontend in the posting, −3 for a backend
  title with some frontend or a neutral title on an all-backend posting; mixed
  roles and full-stack / frontend titles are untouched). Patterns and points are
  settings (`[plugins.backend_focus]`); add `backend_focus` to a profile's scorers
  to use it.
- **`url` column in `applications.csv`** (optional, the posting's link). The
  `applied` scorer reads it and marks that exact posting (`applied.this_job`), so
  "applied to this job" is told apart from "applied to this company before". A link
  past the last column of an older six-column header is read too (#9).
- **`uv run applications`** checks the application log: extra spaces, dates in
  other formats, one spelling per status, exact and likely duplicate rows, cells
  that look garbled, values past the last column. It writes nothing without
  `--write` (which saves a backup first); likely duplicates merge only with
  `--merge`; garbled cells are only reported.
- **Results page redesign** (`viewer.html`). A slim sticky toolbar (search, sort,
  each active filter as a removable chip) with the full filter set in a dialog;
  stat tiles that double as quick filters; run details folded away. Cards are
  about half as tall: your skills in blue, stacks you lack in red, flagged ones in
  amber, the rest behind "+N more"; the score's main reasons inline; one-line
  notes; icon buttons (description, saved posting, research, copy tailoring
  request); same-company roles folded under the top one. Filters: minimum score,
  level, minimum salary (replaces the slider), overall company rating (unrated
  companies kept by default). Filters live in the URL and localStorage. Keyboard
  shortcuts, a jump-to-top button, and the page's own tooltips (hover, focus or
  tap) replace the browser's. The count line now counts matches and
  less-preferred jobs correctly.
- **Marks** (interested / skip / applied, with undo, saved in the browser) and a
  "Marked, all days" view. A job already in `applications.csv` (by its posting
  URL) shows "Applied to this job" and no Applied button.
- **"To save" queue:** the page can't write files, so rows for your own files wait
  there: applications you marked, plus ratings and layoff / WARN notices entered
  in the Companies dialog. One section per file with its CSV rows, "Copy with
  header" for a new file, and one request for Claude Code covering all of them.
- **Companies dialog:** the companies in view (or marked interested, or the whole
  day), unrated or stale first, with ratings, layoff notices from your files and
  research links; an Add form per company (dates default to today); a rating
  request for Claude Code (first 10 by score).
- **Skill names** from job boards are respelled (`Next.Js` → `Next.js`, `Ci/Cd` →
  `CI/CD`, `.Net` → `.NET`) and de-duplicated when cards are built
  (`rtk_core.util.skill_name`). Case-sensitive stack patterns now match tags they
  used to miss (e.g. `\.NET\b` on `.Net`), which lowers some scores.
- The `skills` scorer records `my_skills` on each card, so the results page can
  highlight your skills.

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
