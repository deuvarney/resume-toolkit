# Changelog

All packages share one version (see VERSIONING.md).

## Unreleased

## 0.0.2 (2026-12-27)

- **Changelog fragments** (#21): each change adds `changes/<issue-or-slug>.md`
  instead of editing `CHANGELOG.md`; `uv run toolkit changelog` shows them,
  `--collect` moves them in at release time, `--check BASE` (run in CI on pull
  requests) fails a branch that changes `packages/` without one.
- **Privacy guard in worktrees** (#64): it reads the private files from the main
  checkout when run in a `git worktree`, instead of skipping.
- **Results-page tests in CI** (#65): the workflow installs Chrome and sets
  `REQUIRE_CHROME=1`, so those tests fail there instead of skipping.
- **Failed job pages are retried** (#3): a job page that fails to load goes on a
  retry list (`jobs/retry.json`) and is loaded first by the next run, whatever that
  run's listing window, up to 3 attempts within 7 days. Jobs a rate limit left
  unchecked are queued too, without counting an attempt. Retries go through the
  source's normal page load, so its pacing, backoff and request cap still apply (a
  retry counts toward them), and only sources in the run's profile are retried.
  Errors say "queued for retry, attempt 1 of 3" or "gave up after 3 attempts"; the
  run summary and the page's run details count retries (loaded, still failing,
  gave up, queued). Dry runs don't touch the list.
- **`skills`: `common_skills`, `common_points_each`** (#44): skills nearly every
  posting names (Git, CI/CD, APIs) still show on the card ("also: Git, Docker") but
  are worth `common_points_each` (default 0) instead of `skill_points_each`. Empty
  list (the default) = scores as before.
- **`skills`: `few_tools_threshold`, `few_tools_points`, `known_tools`** (#45): a
  posting read as text that names fewer than the threshold technologies of any kind
  (yours or not, common skills not counted), none you lack or avoid (dealbreakers,
  less preferred), gets at least `few_tools_points` for stack ("+24 stack barely
  named (neutral)"). Off by default (0); jobs with source skill tags never get it.
- **`industry`: `from_description`** (#46): a job with no industry tags is matched on
  the company's own intro (before the first role heading, else the first
  `intro_lines` lines), skipping benefits, pay and legal lines; "healthy" never
  counts, and "security" / "payments" / "insurance" count only next to a company cue
  ("security company", "insurance carriers"). Off by default.
- **Skills no longer match inside domains or email addresses**: "AI" in
  "name@company.ai" or a ".io" domain doesn't count as a skill any more, so a few cards
  lose points they never earned.
- **Posted and found dates** (#47): every job gets `posted_at` (the source's own date
  when it has one, else the listing's "N hours ago" at fetch time) and `found_at` (the
  run that first saw it); older day files are backfilled from their run records when
  shown. The results page sorts by "Posted (newest)" or "Found (newest)" (`sort=age`
  still works, as Posted), filters "Posted / Found within", sorts undated jobs last,
  and cards say "Posted Dec 19 · found Dec 23".
- **Group by posting date and date ranges** (part of #16): a "Group by: Posted date /
  Found date" switch (default Posted) files each job under the day it was posted, up
  to 7 days before it was found; undated jobs, and dates outside that window, stay on
  the day they were found. After a 7-day run each posting day is in the Day menu.
  The Day menu also has "Last 7 days" and a custom from–to range (in the URL as
  `#2026-12-10..2026-12-16`); filters, sort and marks work across it. The viewer
  output keeps `data/dates.json` for the menu.
- **Connected CSV files** (#58): the results page writes the application log, the
  ratings file and the manual layoffs file itself once you connect them (File System
  Access API in Chrome/Edge; no server): backup first (a dated copy beside the file
  when the home folder is connected, the last 20 versions in the browser), other rows
  untouched, header checked, undo from the toast. Copy-and-paste stays the fallback.
- **Applied page** (#59): "📋 Applications" in the Day menu lists the whole log with
  sorting, status / age / needs-follow-up filters and inline status and detail edits.
  The viewer also writes `data/applications.js` (a snapshot of the log) for it.
- **Applied button** (#50): checks the log before queueing a row ("Already logged on
  <date>", with "Add anyway") and writes straight to a connected log.
- **Package tests are isolated** (#6): a root `conftest.py` gives every package test
  an empty home and no local plugin folders (`rtk_core.testing.isolate`);
  `plugins.local_dirs()` takes the `Paths` in use. Baselines and the privacy guard
  still read the real files.
- **Multi-location jobs** (#19): sources can return a job's places (`locations`);
  the company boards read them from what they already fetch (Ashby secondary
  locations, Lever's all locations, Greenhouse offices). `us_location` uses them
  when present (`require = "any"` or `"all"`), so a job whose places are all
  outside the US moves to "Outside the US" after its page is read. Cards show the
  first two places and "+N" (tooltip with all); a bare count says "places unknown".
- **"Applied to this job"** (#20): posting URLs are compared without scheme,
  `www.`, trailing slashes, fragments or tracking parameters (`rtk_core.util.norm_url`),
  and a job found by another source ("Also on") counts as the same job. The page's
  duplicate check on the Applied button does the same.
- **Errors you can act on** (#4): the engine records each job page that couldn't be
  read (`error_jobs`: title, company, link, message, attempt); the page lists them by
  name with an Open posting link and what happened since ("retrying next run
  (attempt N of 3)", "read by the HH:MM run", "gave up after 3 tries"), folds the
  fixed ones under "Fixed since", and counts open ones in the run details. Older day
  files keep their text-only errors.
- **Application logs with a byte-order mark** (#82): the `applied` scorer reads
  `utf-8-sig`, so a log saved as Excel "CSV UTF-8" still matches.
- **Non-US places read as US** (#84): "Berlin, DE", "Bangalore, IN", "Milan, MI",
  "Toronto, CA" and "Americas (LATAM)" are no longer read as US states or the US;
  US cities with the same codes ("Ann Arbor, MI", "Wilmington, DE") still are.
- **Page data file** (#66): marks, notes, snoozed companies, saved views and alert
  settings are saved automatically to `jobs/marks.json` in the connected home folder
  (or a file you choose in Your files), with the same backups as the CSVs, and read
  back when the page opens or comes back into view. Entries merge three ways against
  the copy this browser last synced (a removal sticks; changed on both sides, the
  newer wins; otherwise you pick). The file uses the Export format; Export now also
  carries alert settings. Nothing changes without a connected file.
- **Questions ready** (#67): a card whose application form was read with
  `uv run ats fetch` links its question list ("📝 Questions ready") and drafted
  answers. The viewer output writes `data/forms.js` and matches cards by posting /
  apply URL or job ID.
- **Follow-ups on the Applied page** (#68): a follow-up date per application
  (suggested from the `applied` scorer's staleness rules), a "Follow-up due" filter and
  count, and calendar reminders (`.ics`, one row or every due one) generated in the
  page. Kept in an optional `follow_up` column of the application log.
- **Interview stages** (#69): screen, technical, onsite, offer or other, each with a
  date and a short note, edited on the Applied page as a small timeline; adding the
  latest stage moves the status along (Interviewing / Offer) and sets `updated`. Kept
  in an optional `stages` column (`screen:2026-01-05; technical:2026-01-12:note`).
- Both columns are added to the log's header only when first used; logs without them
  load and are written unchanged. `uv run applications` checks them (dates, stage
  names) and keeps them when tidying.
- **Preferences page** (#73, part of #18): `jobs/preferences.html`, linked from the
  results page toolbar. Edit your skills (with suggestions from saved cards), what you
  don't want (dealbreakers, less-preferred stacks, title words), scoring and source
  limits, per profile, with where each value comes from; changes go to every profile
  (`[plugins.*]`) or one (`[profiles.<name>.plugins.*]`). New profiles extend another,
  optionally from a frontend-leaning template (also in the sample config as
  `[profiles.frontend]`). With `toolkit.toml` connected (File System Access API, no
  server) it saves in place: only the changed values, comments and layout kept, read
  back and checked first, a dated backup and a changelog line, undo; what it can't
  change safely falls back to a TOML snippet. Also a `scripts/jobwatch.sh` command
  builder and a stack-points preview on the latest day.
- **Settings schema**: plugins may declare `settings_schema` (type, range, choices,
  label, help, advanced; `rtk_core.schema`), inferred from `defaults` otherwise.
  `toolkit check` now reports declared settings with the wrong type or range. The
  viewer writes `data/settings.js` and `data/skills.json` for the page. The file-access
  code both pages use moved to `shared.js` next to `index.html`.
- **Prepare application quotes the URL** (#77): the copied `uv run ats fetch '<url>'`
  is one shell word, so a feed's URL with `&`, `;` or `$(...)` can't run anything when
  pasted; only `https://` links are offered.
- **Server errors aren't cached** (#78): 500, 502, 504 and other non-2xx responses
  (except 404) are no longer saved in the response cache, so the next run and the
  retry list (#3) ask the site again instead of replaying the error for a day.
- **A corrupt state file is kept, not overwritten** (#79): a day file or `seen.json`
  that can't be read is moved to `<name>.corrupt-<time>` and the run stops with a
  message (nothing is fetched); a corrupt `retry.json` is moved aside with a warning
  and the run goes on; `--rebuild` reports a corrupt day instead of a traceback.
- **Posting dates for Ashby and Lever, first publication for Greenhouse** (#80, #81):
  Ashby `publishedAt` and Lever `createdAt` give those jobs a posted date (they had
  none, so "Posted within" hid them); Greenhouse uses `first_published` instead of the
  last edit (`updated_at` only when it's missing). Applies to jobs fetched from now on.
- **`toolkit check` warns about unknown settings** (#83): a key in `[plugins.<name>]`
  that the plugin doesn't read (a typo such as `applied_befor_months`) is listed with
  a "did you mean", as is a section for a plugin that isn't installed. Plugins
  without defaults list their keys in `extra_settings`.
- **Ages and salaries** (#85): "A Minute Ago", "a day ago", "N weeks ago" and
  "N months ago" are read; "2M-5M" is millions (an "M" that starts a word, as in
  "Monthly", isn't).
  Annual figures above $1.5M (`MAX_PLAUSIBLE_SALARY`, often another currency) count as
  not listed, so they score neutral instead of earning the top salary points.
- **Profiles can change plugin settings**: `[profiles.<name>.plugins.<plugin>]` overrides
  `[plugins.<plugin>]` for runs with that profile (merged down `extends`), e.g. a
  `strict-stack` profile where common skills earn no stack points. `toolkit check` warns
  about unknown keys there too. Sample: `[profiles.strict-stack]` in `examples/user/toolkit.toml`.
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
