# Resume & Job Application Toolkit

This project holds the user's base resume, tailored variants, and the source
material behind them. When the user provides a job description, tailor the resume
(and a cover letter if asked) following the rules below.

**Everything about the user lives in private, git-ignored places:** `CLAUDE.local.md`
(loaded automatically: who they are, the contact block, which employer is the
current/previous/oldest role, their file prefix, their standard skills lines, known
issues) and the `user/` folder (or wherever `RESUME_TOOLKIT_HOME` points): the config
`user/toolkit.toml`, `user/base/`, `user/reference/`, `user/tailored/`, `user/jobs/`.
If one is missing, ask the user rather than guessing. **Never copy anything about
the user into a tracked file** (this file, `packages/`, `tests/`, `examples/`, docs).

**Code:** a monorepo of packages under `packages/` (see README.md for the map and
how plugins work, VERSIONING.md for versions). **New user?** `uv run toolkit init`
copies a fictional user's version of every input from `examples/` into `user/`.

## Hard rules

1. **Never add untrue information.** Only use facts present in `user/base/`, `user/reference/`
   (including `user/reference/confirmed-skills.md`),
   or stated by the user in conversation. If a job asks for a technology the user does not have,
   leave it out and say so rather than stretching. Do not infer a skill from an
   adjacent one.
2. **One page — every resume must fit on a single page.** Keep the structure fixed:
   5 bullets for the current role, 4 for the previous role, 2 for the oldest role
   (named in `CLAUDE.local.md`), 6 skills lines. If something new goes in,
   something comes out.
   **Length budget at 10pt** (measured from one-page resumes submitted in this
   layout; one printed line holds about **115 characters**, bullet included):
   | Section | Limit | Submitted range |
   |---|---|---|
   | SUMMARY | 4–5 lines, **≤ 550 chars** | 421–543 |
   | Current-role bullets | 2 lines each, **≤ 220 chars** | 149–220 |
   | Previous-role bullets | 2 lines each, **≤ 200 chars** | 131–195 |
   | Oldest-role bullets | 1–2 lines, **≤ 170 chars**; ≤ 115 to stay on one line | 114–168 |
   | Skills lines | **one line each, ≤ 113 chars** | 68–113 |
   | Whole resume | **≤ 3,650 chars** of text | 3,401–3,629 |
   - One bullet in a role may run to 3 lines (about 330 chars) only if another
     bullet in the same role fits on 1 line (≤ 115 chars), and the whole-resume
     budget still holds.
   - Don't leave a short tail on a wrapped line: if a bullet spills 1–3 words onto
     its last line, trim it to end a line earlier (e.g. "serving millions
     ~~of users~~").
   - Before saving, measure every section and the total and report them. Anything
     over budget gets cut before it's shown to the user.
3. **No internal vendor or product names.** Describe them generically
   (e.g. "medical claims software", not the vendor's name). This applies to
   third-party products and internal service codenames alike.
4. **Sole ownership language only.** Never "co-designed", "co-wrote", "helped with",
   or "contributed to". The user led the designs; write them that way.
5. **Vary the opening verb of every bullet** within a section. No repeated
   "Built"/"Designed" openers.
6. **No bloat.** Cut tool names that don't carry the claim (the Skills section is
   where products get listed), parenthetical inventories of UI elements, and any
   bullet that only restates another bullet at a higher level.
7. **Don't over-specify internal failures.** Outside readers lack the context;
   describe the class of problem and the fix, not the individual tickets.

## Format

Plain text. `➢` bullets. Section order: SUMMARY, EXPERIENCE, SKILLS, EDUCATION.
Each role is two lines, company line then date line:

```
Acme Corp | Remote - Staff Software Engineer
JANUARY 2024 - CURRENT

➢ bullet
```

Dates in ALL CAPS. Skills lines read `➢ Category: item | item | item` (one colon).

**Wording:** no filler intensifiers. Never use: significantly, sophisticated,
rigorously, seamlessly, elegant, comprehensive, mission-critical, cutting-edge,
robust, diverse, numerous, essential. Say what was built and what changed instead.

**Fitting the page:** when other bullets grow, the oldest role's bullet is the
first lever (the exact trim is in `CLAUDE.local.md`).

## Tailoring workflow

1. Read the job description and pull out: the named stack, the stated
   responsibilities, and the explicit nice-to-haves.
2. Start from `user/base/<P>Resume_Base.txt`, not from another tailored variant
   (`<P>` is the user's file prefix, in `CLAUDE.local.md`; it may be empty).
3. Retitle the header line to the role's title **only if the header still fits on
   one line**: the title may be at most 23 characters (the length of "Staff
   Software Engineer"). Longer titles ("Senior Software Engineer", "Senior
   Frontend Engineer") fall back to "Software Engineer".
4. Rewrite the SUMMARY around what the posting actually asks for.
5. Reorder bullets by relevance to that posting — the two most relevant lead.
6. Build the SKILLS section as **5 standard lines + 1 posting-specific line**:
   - `Frontend:`, `Backend:`, `Data:`, `Cloud & Infrastructure:` (reweight items
     toward the posting, each line ≤ 113 chars)
   - the user's standard AI line (in `CLAUDE.local.md`), if they have one
   - one line the posting cares about, e.g. `Security & Identity` (fraud/security),
     `UI Craft` (frontend-heavy), `Testing & Quality`, `Observability`.
   Keep `Data:` as its own line rather than merging it into Backend.
7. Save as `user/tailored/<Company>/<P>Resume_<Company>.txt` (one folder per company).
8. Render: `uv run resume-render user/tailored/<Company>/<P>Resume_<Company>.txt`. It
   writes `.html`, `.pdf`, `.png` and the Markdown copy (`.md`, generated: don't
   edit it by hand), then runs the **resume checker** and prints every section's
   length against its budget (hard rule 2). It must report **1 page** (exit 2 =
   spilled over) and no checker errors (exit 1); fix both, re-render. Look at the
   `.png` preview before reporting. See "PDF output" below.
9. Report what changed, the section lengths, the page count, and separately call
   out anything deliberately **not** added because it would be untrue. Also flag
   posting requirements that don't belong on the resume but the user should confirm
   before applying: travel, on-call rotations, security clearance, relocation or
   in-office days, work authorization.

## Resume profiles (rules)

A document may have a profile chosen for it (`uv run resume-rules list`, `show <id>`; the choice is in
`<home>/rules/assigned.json`). When it does, its page count, counts, lengths, wording and tone replace the
defaults in hard rules 2, 5 and 6; hard rules 1, 3, 4 and 7 always apply. `resume-render` and `resume-lint`
follow it. Shipped profiles come from rules plugins (`default/...`); the user's are `mine/...`.

## Cover letters

Start from `user/base/<P>CoverLetter_Base.txt` (never from another company's letter) and
follow `user/reference/cover-letter-template.md`: **introduce first** ("I am excited to
apply for...", who the user is, why this company), a paragraph connecting the team's needs
to the user's background, **3–4 story bullets with results** from the template's bullet
bank, a "what excites me most" paragraph, a short close. **Never mention gaps.** No
filler or slogans. **280–340 words.** Save it next
to that company's resume: `user/tailored/<Company>/<P>CoverLetter_<Company>.txt`, in the
plain-text layout of the template (blocks separated by blank lines; bullets start
with `* `), then render it the same way:
`uv run resume-render user/tailored/<Company>/<P>CoverLetter_<Company>.txt`.
It must also fit on one page. Date format: "12th November 2026".

## PDF output

`uv run resume-render <file.txt>` (package `rtk-documents`) parses a resume or cover
letter `.txt`, builds its page with the format set in `[documents]` of
`user/toolkit.toml`, and writes it with each listed renderer next to the `.txt`
(`-o` for elsewhere). Cover letters are detected by "Cover" in the filename.
`uv run resume-lint <file.txt>` runs only the checker.

- **Format** (`rtk-format-classic`): the classic one-page resume and letter, a
  Google Docs-style layout (blue top rule, name | title, blue small-caps section
  heads, ➢ bullets; letter: bold blue name, Hiring Manager block, ● bullets). The
  pages are `packages/format-classic/src/rtk_format_classic/{resume,letter}.html`;
  change the look there, never per document. Its budgets are `[plugins.classic]`.
- **Renderers:** `html`, `markdown` (rtk-documents), `pdf` and `png` (rtk-render-chrome,
  headless Chrome + Quick Look), `docx` (rtk-render-docx, Word copy for sites that
  ask; the PDF stays the one-page reference). Pick them in `[documents] renderers`.
- **Resume checker** (linters): `structure` (sections, 5/4/2 bullets, 6 skills lines,
  ALL CAPS dates), `length` (hard rule 2 budgets incl. the 3-line exception),
  `wording` (filler words and shared-credit phrases), `opening_verbs` (rule 5),
  `tails` (1–3 word last lines, an estimate at ~115 chars/line: warnings).
- **Font:** Proxima Nova if installed; otherwise Avenir Next, tuned tighter so line
  breaks match Proxima Nova's. The character budgets assume this.
- **WYSIWYG:** opening the `.html` in Chrome shows exactly the PDF page, with
  editable text and a live "fits / over by N pt" badge; Cmd+P → Save as PDF matches.
  Browser edits don't flow back to the `.txt`, so lasting changes go in the `.txt`.
- **Submitted documents stay frozen** (see below): never re-render over a PDF that
  was already sent.

## Submitted resumes are frozen

Once the user has submitted a resume or cover letter, never edit it — not to apply new
rules, fix typos, or sync with what was sent. If the same company comes up again
(a second role, a re-application), write a new file in its folder with the role in
the name, e.g. `user/tailored/Acme/<P>Resume_Acme_Staff-Platform.txt`.

## Personal details and claims (resumes, cover letters, application answers)

- **Never mention where the user lives or their time zone** (no city, state, region, or
  "Eastern"). The contact block deliberately has no location. If a role needs US
  coverage, say "US business hours" without saying where from.
  **One exception:** an application form field that asks for
  location ("Location", "Current location", "City, State") gets
  `form_location` from `user/reference/applicant-profile.toml`. Free-text answers still
  never mention it.
- **Never imply a relationship with the company or its products** ("I've used X
  for years", "X has been part of my career") unless the user has said so. Admiration
  for public facts about the company is fine; personal history with it is a claim.
- **Company research** (news, acquisitions, product announcements) is welcome when
  it sharpens a cover letter. Use public facts about the *company* only, never
  infer anything about the user from it, and list the sources in the report.

## Application questions

Short free-text answers should sound like the user, not like generated text. Avoid em
dashes, avoid three-item parallel lists, let one sentence run shorter than the
others, and prefer concrete phrasing over polished phrasing. Offer two or three
variants and let the user pick.

**Answer bank:** `user/reference/answers/` (see its README). Start drafts from the
matching file; add each new question wording under `Seen as:`; when the user picks or
edits an answer for a real application, save the user's version back with `Used:
<Company> (<date>)`. Factual fields (authorization: yes; sponsorship: no) come
from `facts.md` and `user/reference/applicant-profile.toml`. Questions in
`open-questions.md` need the user's answer first. Never fill EEO/demographic questions
and never submit a form; the user submits.

## Known issues to flag, not fix silently

Listed in `CLAUDE.local.md` (they involve the user's work history).

## Backlog

Known defects and follow-ups are GitHub issues (`gh issue list`). File new ones with
`gh issue create` in the same shape: a title, labels (`bug`/`enhancement` plus an
`area: ...` label), then Problem, Seen, Where, Proposed fix, Done when. Issues are
public: no personal details, private source names, or copied posting text.

## Tests

Every change to `packages/` adds a changelog fragment, `changes/<issue-or-slug>.md`
(see `changes/README.md`), never an edit to `CHANGELOG.md` itself.

`make check` (lint, format, types, READMEs, all tests; 10 to 20 minutes) before and after any
code or config change; `make fix` formats and auto-fixes. Each feature has a testing guide in
`docs/testing/` (index: `docs/new-version-testing.md`) and a description in `docs/features/` (index:
`docs/using-the-pages.md`): a feature change updates both in the same change. The pre-commit hook
(`make hooks`, already on here; `FULL_TESTS=1 git commit` runs every test) runs the privacy guard, lint, types, READMEs and the
fast tests on every commit; never bypass it with `--no-verify` unless the user says so.

- **Package tests** (`packages/*/tests/`, tracked): each package tested on its own
  with made-up inputs (Jane Doe resume, Acme jobs, an OR/NM location profile) and
  the **sample** config `examples/user/toolkit.toml` (via `rtk_core.testing`).
  **Never put the user's real details, home states, or copied job-posting text in a
  test file.**
- **Baselines** (`tests/test_baseline.py`, marker `baseline`): re-check every saved
  posting and re-score every saved day with the user's own `user/toolkit.toml`,
  compared with `tests/baselines/*.json` (git-ignored). A failure lists what
  changed; if intended: `uv run pytest tests/test_baseline.py --update-baselines`.
  New postings since the last baseline don't fail it.
- **Privacy guard** (`tests/test_privacy.py`): reads the user's name, contact
  details, employers and file prefix from the private files at test time and fails
  if any appears in a file git would track. Run it before every commit.
- **Samples** (`tests/test_examples.py`): the sample config passes `toolkit check`,
  every sample file loads, the sample resume passes the checker and renders to one
  page. Keep `examples/` in step when an input format changes.
- `uv run pytest -m "not baseline"` skips the baselines (what a fresh clone runs).
  Chrome-based tests skip when Chrome is missing.
- A known gap can be recorded as `@pytest.mark.xfail(strict=True, reason=...)`.

## Job watcher

Finds remote jobs worth tailoring a resume for. `scripts/jobwatch.sh` runs
`uv run jobwatch` with a **profile** from `user/toolkit.toml`: which sources,
checks, scorers and outputs to use. `--profile NAME` picks another, `--sources a,b`
overrides the sources, `--profiles` lists them, `--rebuild [DAY]` redraws a page
with no requests, `--dry-run --max-pages 3` tests, `--help` for the rest. The page
opens at the start and fills in live; Ctrl-C keeps what was checked.

| Where | What |
|---|---|
| `user/toolkit.toml` | Private. Profiles + every plugin's settings, with a changelog at the top. Sample with every setting explained: `examples/user/toolkit.toml`. Validate: `uv run toolkit check` |
| `packages/jobwatch/` | The engine: dedupe by job ID, the day's merged state, saved postings, live progress, crash recovery, run lock. Never talks to a website itself |
| local plugin folders | Sources or other plugins kept outside this repo, listed in `[toolkit] plugin_dirs` of `user/toolkit.toml`. Any rules specific to them are in `CLAUDE.local.md` |
| `packages/source-boards/` | Source `boards`: company boards on Greenhouse/Ashby/Lever via public feeds, listed in `[plugins.boards] boards`. The same job found by two sources gets an "Also on" link (company + title, one per source; never hidden) |
| `packages/checks/`, `packages/eligibility/` | Checks `title`, `us_location`, `stack` (dealbreakers, less preferred, flags), `eligibility` (home states, `uv run eligibility`) |
| `packages/scoring/`, `packages/signals/` | Scorers for the 0–100 fit score; `applied` (chip from `user/reference/applications.csv`), `company_signals` (ratings, layoffs, research links; `uv run company-signals`) |
| `packages/outputs/` | Outputs `viewer` (results page; template `viewer.html` there) and `report` (`user/jobs/<day>.md`) |
| `user/jobs/` | Results: `index.html` + `data/<day>.js` (+ `data/applications.js`, a snapshot of the application log for the page's Applied view), `preferences.html` (edits `user/toolkit.toml` through a connected file; reads `data/settings.js`), `shared.js` and `shared.css` (the pages' shared file-access code and look); the results page has tabs Jobs · Applications · Files (`#files`: every connected file, its backups and Restore) · Profiles, `<day>.json` (merged state), `seen.json`, `retry.json` (job pages that failed to load, retried first next run), `postings/<id>.md` (use as the job description when tailoring), `logs/jobwatch.log` and `errors.log` |
| `user/reference/applications.csv` | Private. The user's application log (company, role, salary, applied, updated, status, url; optional `follow_up` and `stages` columns, added by the results page's Applied page). **Outcomes are incomplete** (statuses weren't always updated), so don't draw strong conclusions from status counts. When the user says they applied somewhere, append a row (date as YYYY-MM-DD, status `Pending`, the posting's link in `url` when known). `uv run applications` checks it for duplicates and odd dates (`--write` tidies, after a backup) |
| `user/reference/company-ratings.csv`, `user/reference/layoffs/*.csv` | Private. Ratings (one row per company + source, newest `checked` wins) and layoff/WARN exports the user downloaded |
| `packages/server/` | Optional: `uv run toolkit-server` serves the same pages from this machine with files connected, plus a Toolkit tab for the commands. The pages must keep working from `file://` without it; a page feature needs both (the server mirrors the browser's file API in `web/server.js`) |
| `packages/apply/` | `uv run ats fetch <url>`: company-site posting + application form via public feeds, questions mapped to the answer bank. **Run `fetch` only on jobs the user names, never in bulk.** `harvest` grows `user/reference/answers/question-catalog.md`; `catalog` rebuilds it offline |

### Constraints for every job source (do not change without the user's say-so)

- **Respect each site's terms and robots.txt.** Before adding a source, check both;
  prefer feeds a site publishes for this (the job-board source uses the public
  Greenhouse/Ashby/Lever feeds). Never scrape or bulk-fetch a site whose terms
  forbid automated access without raising it with the user first.
- **Identify honestly:** user agents name the script. Never spoof a browser or work
  around bot checks.
- **Pace gently:** a randomized pause between requests, backoff on 429/503, and a
  request cap per run. Sources enforce floors the config can't lower; don't lower them.
- **Repeat-safe:** several runs a day merge into one daily page (🆕 marks the latest
  run's finds). Dedupe is by job ID only: a job shown on an earlier day never
  reappears. Don't dedupe by company + title; the same title can be a different role.

### Company ratings and layoffs

- **Never scrape or bulk-fetch review sites** (Glassdoor, Indeed, Blind, Comparably,
  Levels.fyi): their terms forbid automated access. The watcher only reads local files.
- When the user asks to look up ratings (e.g. "rate today's top matches"), run
  `uv run company-signals --unrated` for the list, then use a normal web
  search per company, a handful at a time, and append one row per source found to
  `user/reference/company-ratings.csv`: the rating and review count as the source shows
  them, `checked` = today (YYYY-MM-DD), and the page URL. If no rating is found,
  write nothing (or a row with `not found` as the rating and a note). Never estimate
  or carry a number over from a different company with a similar name. Report the
  sources.
- Layoff data comes only from files the user downloads. Note the source's terms when the user
  adds one (layoffs.fyi: free for editorial/research/educational use with
  attribution; WARN notices are public records, but check each aggregator's terms).

### Demo site (GitHub Pages)

`scripts/build_demo.py` builds a public demo of the results and preferences pages from
`examples/` and `demo/` plus a few public company boards (`docs/demo-mode.md`). It never
reads `user/`. **Never put anything about the user in `demo/`.** When a page feature is
added or changed, check the demo: it must work without a server, or `demo/demo.js` shows
a labeled simulation, and the feature table in `docs/demo-mode.md` gets a row. Do not
publish full posting text: cards keep a short excerpt and link to the original.

### Updating the rules

When the user asks to change what the watcher finds, skips or scores:

1. Edit the plugin's section in `user/toolkit.toml`, not the code. Only touch a
   package if the change can't be expressed as a setting (a new kind of rule: a
   new plugin, or a new setting with a default).
2. Test: `uv run pytest`. Review any baseline differences with the user; if
   intended, accept them with `uv run pytest tests/test_baseline.py --update-baselines`.
   Then `scripts/jobwatch.sh --dry-run --max-pages 3` and read `user/jobs/dry-run.md`.
3. Add a dated line to the changelog at the top of `user/toolkit.toml`.
4. Dealbreakers must reflect what the user actually lacks (hard rule 1). When the
   user confirms a skill, remove it from `[plugins.stack.dealbreakers]` and note it
   in the changelog.
5. A new or changed setting that every user needs goes in `examples/user/toolkit.toml`
   too (with a comment), and a layout change follows VERSIONING.md (config_version).
