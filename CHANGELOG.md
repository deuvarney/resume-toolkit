# Changelog

All packages share one version (see VERSIONING.md).

## Unreleased

## 0.0.3 (2027-01-01)

**Highlights.** A local server (`uv run toolkit-server`) with your files already connected; a document editor with
resume and cover letter rules and layouts; application forms and answers in Prepare; editing your profile from a job
card; role focus scoring for any kind of role; a Storybook and a fuller demo; a testing guide, a visual walkthrough
and security reviews.

**Upgrading from 0.0.2**

- Run `uv sync` after pulling, and restart `toolkit-server` if it is running.
- Your `toolkit.toml` still works (config version and plugin API are unchanged). To use role focus, add
  `"role_focus"` to your profiles' `scorers`.
- Some scores can drop: one tool written two ways ("Node" and "Node.js") now counts once.
- If you set up a fresh clone of 0.0.2 and `toolkit init` crashed, that is fixed here.

**All changes**

- Every shipped setting explains what it does and what changing it does; tooltips set the toml key, section and default apart (#113).
- The welcome dialog fits a tablet in landscape; dialogs size to the visible screen (#123).
- Demo: the "Run type" picker is called "Profile" (#118).
- Resume and cover letter profiles: a `rules` plugin kind, a default plugin with 22 to start from, your own saved from the document editor, `resume-rules`, and a checker and renderer that follow the one chosen (#124). The demo's editor offers the default profiles too. The editor has its own dropdowns, dialogs, switches, steppers, sliders, color picking and removable values, with changed settings marked.
- **Page preview** (#124): the editor says whether the page fits, and the server's Prepare dialog previews your documents with any profile. A cover letter profile's bullet mark and name size now apply to the letter's own elements. The demo's preview uses the classic format's stylesheet and shows what each rule changes.
- **Layouts** (#124, #130): a Layout tab with 21 resume layouts, including skills in a right or left column, header styles, heading decorations, dates on the right and a timeline line. Each is a set of design settings you can keep adjusting and save as your own; rules plugins can supply their own with `layouts()`. Prepare can preview a document in any of them.
- **Cover letter layouts** (#135): the Layout tab offers 12 for letters too, named like the resume ones so the pair can match. **Prepare** has a clearer Fit tab, and a panel for previewing with rules and a layout, with each choice described.
- **Editor** (#139): click a part of the page preview (or Tab to it and press Enter) to open the setting that controls it, or its line in the text.
- **Editor** (#141, #144): asks before dropping unsaved rule, layout or design changes; the page preview rescales with the window.
- **Dropdowns** (#145): the results and Profiles pages use the toolkit's own, like the editor. `controls.js` moved to `rtk-outputs` and is written next to the pages.
- Tests compare the demo's preview with the real format's markup (#142), and the fits-on-one-page readout with rendered PDFs (#143).
- **Editor: Compare and Posting tabs** (#150, #149): what a document changed against its base, and which skills a saved posting names that the document mentions or doesn't. They only report.
- **Editor: Mark as sent** (#151): a marked document can't be saved over or rendered again (`resume-render` refuses too); Save as a copy still works. Marks are kept in `reference/sent.json`.
- **Editor: Word copy** (#152): makes and downloads the `.docx` of the open document.
- **Ratings and layoff notices** added on the results page are written to their file at once when it is connected (as marking a job Applied already does), with Undo; unconnected, they still wait in To save. So does a re-application added with "Add anyway". With the local server the To save button only appears if something could not be written.
- **Local server** (#15): `uv run toolkit-server` serves the same pages from your machine with your files already connected (in any browser), and a Toolkit tab to run the watcher, redraw a day, check and render documents, read one application form and run the config and file checks. The static pages work as before without it. It listens on 127.0.0.1 only, needs the key it prints at start, and writes only the files the pages already write.
- **Pull request labels** (#154): `full-tests` runs the whole suite on macOS, PDF and one-page tests included;
  `skip-tests` runs no tests; `automerge` merges once checks pass. Locally, `FULL_TESTS=1 git commit` runs every test.
- **Running the job watcher from the server** (#158): the results page moves to today and fills in as the run goes, with a progress bar and cards sliding in. The Run button spins while a run is going and reopens the log; the dialog shows no form until it ends, so a second run can't be started.
- **Clean consoles** (#162, #163): asking the server for an optional file is no longer an error, and previews are given no scripts to block.
- **Demo** (#164): the combined view of the profiles says what it is.
- **Tighter job cards**: score and salary share a line, status chips sit with location and dates, and rows are closer together.
- **Storybook** shows the results page in each state (cards, edit mode, the dialogs, description highlights, What's new), with made-up jobs.
- **Edit your profile from the results page** (#165): a pencil turns on edit mode, where a skill, a location or a title's words open what you can say about them, for every profile or chosen ones. While editing, warnings, "less preferred" notes and rejected or outside-the-US jobs have their own "Change…" buttons. An open description colours in what your profile says about, and selected words can be filed as a skill, a title phrase or a place. Changes go to toolkit.toml (home states to the applicant profile) with a backup and undo. The server now lets the pages read and write the applicant profile.
- **What's new** (#166): an animated slideshow with a picture per feature, opened from a settings menu (in the demo, the Settings page) and shown once per browser to someone who has used the pages and again when the highlights change; a releases page lists earlier versions.
- A new `role_focus` scorer (#17, #107): name the kinds of role you want more or less of, in your own words,
  for any field. It starts empty, and `backend_focus` is unchanged.
- **Security review** (#170): a checklist in `docs/security.md`, part of cutting a version. Fixed: a feed's company or title
  can't start like a spreadsheet formula in the application log; the server sandboxes rendered documents; third-party
  CI actions are pinned.
- **Prepare shows the application form** (#196): after you ask for one job's form, its questions appear in Prepare with\n  your saved answers and what is left to you. A form already read shows without asking again.\n
- The posting is matched by best fit (title, location, posting date), with what differs from the job's card
  marked (salary included) and the other candidates linked. Every place the job is listed is linked and saved
  beside the form. Answers can be added or edited in place; questions that are yours alone (demographic,
  consent) are never saved.
- Prepare has a Fit tab, as the demo does, and the demo shows the same matching panel and question groups. Without
  a server, the copied fetch command carries the company, title, location and date for the same best match.
- **New setups**: the privacy check no longer fails after `toolkit init` on the sample files' made-up names. It looks for what you have changed in them (#217).
- **Accessibility pass** (#26): axe-core runs in the page tests (tests only, vendored
  under `packages/outputs/tests/vendor/`) on every page, dialog, menu and the calendar
  in both themes, with no serious or critical findings left. Fixed: muted-text and
  count contrast in both themes, the calendar as a real grid (rows, column headers,
  day labels that match what's shown), labels that hid visible text (snooze, follow-up
  chips), focusable scroll areas, a "No rating" icon role. Added: a skip link on each
  page, keyboard Up/Down/Home/End/Escape in menus, skill-chip meanings in text (✗ / ⚑
  and screen-reader words), live runs announced by phase instead of every count, a
  switch to turn single-key shortcuts off, and reduced motion for every animation.
- **Theme switch**: System / Light / Dark in the top bar of every page, kept per
  browser (`rtk.theme`), applied before the first paint; native controls follow it.
- **Fix: backups and connections made right after opening a page** were overwritten
  when the browser's storage answered late (common on `file://` pages): stored backups
  are now merged in by time, and a connection made in the meantime is kept.
- **Results page redesign** (#92): one shared stylesheet, `shared.css` (type scale,
  spacing tokens, buttons, inputs, badges, ⓘ tooltips, dialogs), now used by the
  results, Applications, Files and preferences pages; the viewer output writes it next
  to `shared.js`.
  - Page tabs: Jobs · Applications · Files · Preferences (`#applications`, `#files`).
    One toolbar row: dates, Group by, search, sort, Filters, Views, Companies; the counts
    are one row of small chips (still quick filters); run details fold.
  - A **date calendar** replaces the Day menu: a month view with a dot under each date
    that has data (found days, or posting days from `data/dates.json` when grouping by
    posting date), sized and counted by jobs, the newest run's days marked; click a day,
    click another for the range, Cmd/Ctrl-click to add or remove days, or drag; presets
    Today, Last 7 days, This week, ★ Marked; full keyboard support. The pick goes in the
    URL: a day, `from..to`, or a list `#2026-12-19,2026-12-21` (the range loader accepts
    lists; each job once). Old links keep working; a day without data shows as empty.
  - Cards: score badge and salary on the side; status chips (new, applied, warnings)
    apart from quieter facts (workplace, location, level, dates); the score's main
    reasons in whole words with "why this score" for the full list; three labeled
    actions (Open, Prepare, Note) and a More menu (description, saved posting, company
    site, compare, tailoring request, research links, snooze); marks set apart.
    Shortcuts unchanged.
  - Dialogs: focus starts on the first control (not Close, no highlight), a one-line
    intro with ⓘ for the rest, the main action disabled when there's nothing to do,
    Filters in foldable sections that say what each is set to, a footer that's always
    visible, and the page behind doesn't scroll.
  - Applications page: statuses grouped (Active · Interviewing · Closed, from the log's
    own spellings) plus "need a follow-up" and "due"; the status is a coloured pill
    you click to change; the follow-up is a small chip that opens its date, suggestion,
    reminder and Clear; Applied and Updated share a column.
  - **Files page** (`#files`, replacing the "Your files" dialog): the home folder
    connection, then the application log, company ratings, layoffs file, page data
    (`marks.json`) and `toolkit.toml`, each with its path, status (via the folder, via
    its own file, not connected, permission needed, missing), when this browser last
    read and wrote it, the header check, its backups (dated copies beside it; versions
    in this browser with Download and Restore, which asks first and backs up the
    current text) and Choose / Allow / Disconnect. To save's "Connect your files", the
    Applications page and the preferences page ("All files…") open it. One handle store
    for both pages (`shared.js`).
  - Narrow screens: no horizontal scrolling; header, tabs, toolbar, cards, tables and the
    calendar reflow.
- **Preferences page**: each plugin's settings are a block of their own, with clearer
  section and block headings and more room between them.
- **Using the pages** (#97): a short guide in `docs/using-the-pages.md`, and backup notes in the README (#98).
- **Storybook is built on pull requests** (#146).
- **Chrome gets a second go** (#99): when a PDF or PNG render produces nothing in time on a busy machine, it is tried once more.
- The Applications tab count now updates as soon as a job is added to the log.
- **Answers page, document views and Next steps in the demo** (#105, #110): a prototype of viewing and editing the answer bank per profile, a queue of questions waiting for an answer (four wait, the rest are already answered), and the base resume and cover letter shown as documents with an editor that previews as you type, a rendered-markdown skills export, a resume import with a drop zone, and downloads, all on the demo's pretend disk and in the toolkit's own answer-file format. Prepare answers from that bank (using the profile a job came from) and tailors from the base resume on the disk. A "Next steps" panel guides a visitor one step at a time. The demo opens in the light theme. The page-test harness can now serve a page's own HTML. Fixes a demo helper that set `disabled="null"` for a null attribute. The demo gets a Settings page behind a gear button (theme switch, Next steps options, reset the list or the whole demo), and the Next steps panel keeps a collapsed list of finished steps with "Do it again".
- **Description button** (demo site): a job card's description toggle is now its own labeled button beside Prepare and Note, no longer the first item of the More menu. The `d` shortcut is unchanged.
- **Demo:** the Documents tab is highlighted on the Documents page.
- Demo: a Documents page, the local server's editor on sample documents with a simplified preview and checks.
- **Preferences page tabs** (demo site): the preferences page now has the same page tabs as the results page (Jobs, Applications, Files, Preferences), replacing the "Results" button, so navigation stays in one place. The tab styles moved into `shared.css`.
- **Results toolbar** (demo site): the count line ("Showing all N jobs…") moved beside the quick filters and was shortened, the run-details summary lists only what was dropped (rejected on stack, outside the US), and its details open as a small popover instead of pushing the page down.
- Demo: the Documents page has its own tour, and a tour step on a dropdown now lights up the dropdown
  (the Profiles tour's third step pointed at nothing).
- Demo: a welcome dialog with an animated walkthrough on the first visit (replay it from Settings), and an engineering page with architecture and workflow diagrams.
- **Dropdowns**: the list opens over the page, so one near the bottom of a table or dialog is no longer cut off or scrolled inside it.
- **Results page**: the latest day is no longer empty when a run found jobs but none were posted that day, as just after midnight. It shows what the run found and says so.
- **Server**: the status line after **Generate PDF** says so, instead of "render finished".
- **Server**: documents work again when the home folder, or `base/` or `tailored/` in it, is reached through a
  link (a synced folder, say). The document list failed with an error, so the editor and Toolkit page were empty.
- **A stray "null" on the results page** (#103): the Views dialog showed the word "null" under "No saved views yet", and the "your filters hide all jobs" message ended with "null" when there was no search term. `replaceChildren()` writes the word for a `null` argument; both calls now pass nothing instead.
- **Scoring**: one tool written two ways ("Node" and "Node.js", "Postgres" and "PostgreSQL") counts once, so a single mention no longer earns points twice.
- **Posting tab**: a base document, or a company with no saved posting, can be checked against a recent saved job;\n  a loading spinner and clearer empty and result states. In the demo it works with the listed jobs.\n
- **Preferences page, redesigned**: sections with a side navigation (tabs on narrow
  screens), a settings search and a "Changed only" filter; a coloured, labelled badge
  and legend for where each value comes from (default, your `[plugins]`, a profile,
  unsaved, a problem); help in ⓘ tooltips; plumbing (URLs, files, caches, back-off)
  under Advanced; a type scale, spacing scale and one button system in light and dark.
  A **regex tester** behind every pattern setting (Python syntax translated where it
  can be, what JavaScript can't run the same way said; highlights your own text and
  counts matches in saved titles or postings; "Use this pattern"). A **save bar** and
  **Review & save** dialog (Cmd/Ctrl+S) listing each change with its target table and
  what it adds or removes, an editable changelog line, Save / Copy snippet / Copy
  command. Generic role **templates** for new profiles: Blank, Frontend-leaning,
  Full-stack balanced, Backend-leaning, Platform / DevOps, Data / ML, Mobile.
- **Settings schema**: a type a plugin declares now overrides the "advanced" flag
  inferred from a bare default (`[]`), so "Skills you have" and "Common skills" show up
  front instead of under Advanced.
- **Results page wording and the Prepare button**: the Prepare button on a job card is now a filled primary button, so the most useful action stands out. Texts that said "Claude Code" (copy-request buttons, toasts, tips and dialog notes) now say "your agent". In the demo's Next steps panel, opening a step's page finishes that step, and an open panel and its count follow the state instead of going stale.
- **Preferences page renamed "Profiles" and scoring groups collapsed**: the page's visible name (title, heading and tab on the results and settings pages) is now "Profiles" (the file is still `preferences.html`). Each scoring group is a collapsed card whose summary shows "All defaults" or the values you set, with Expand all / Collapse all; searching opens the groups that match.
- **Releases from tags**: pushing a `vX.Y.Z` tag publishes the GitHub release with that version's changelog section.
- **Toolkit page**: **Run problems** no longer reports a waiting job page when none is waiting, and names the source and try count when one is.
- **Run banner**: says how many new jobs are matches and how many were rejected, so it agrees with the pills.
- **Saved answers**: a pasted answer can no longer add headings or fields to the answer bank by using a carriage
  return in place of a new line.
- Local server: a document editor with live preview, lengths and checks; Prepare reads a job's application form; run the watcher from the results page; the config is checked after saving Profiles; run problems, log tidying, catalog growth and first-time setup on the Toolkit tab.
- Local server: a clearer run form with sources to tick, documents listed by company, colored output in a panel that stays in view, and no replace question unless a document was probably sent (the old PDF is kept in previous/). `ats fetch --company --title` finds a role on the company's public board when the link doesn't work.
- **Edit profile**: a choice's explanation wraps inside the dialog instead of running off the screen.
- **Storybook**: the controls, shared styles and page layouts on their own (`storybook/`). The demo site publishes it and links to it from the page footer.
- **Browse terms** (#103): the preferences page's write-in lists get a "Browse terms…" button beside Add, so you don't have to type everything: skills (yours, common, counted tools), unwanted and flagged stacks, title words (unwanted, area, role) and title bonus words, the wording check's banned words and shared-credit phrases, and the application statuses that count as stale. It opens a dialog with a catalog for that kind of list (800+ technologies, 140+ title words, filler words, credit phrases, statuses), a search box that also takes a new term, a letter rail that follows the list, and filters for the terms your other profiles use, the skills seen in saved postings, and what you have selected. Several terms are added at once; ones already in the list show as added. The dealbreakers that reject a job from its title can only name an existing dealbreaker, so that list offers just those. The catalogs are `terms.js`, copied next to the pages.
- **Testing guide**: one file per feature in `docs/testing/`, with manual steps, expected results and the
  automated tests, and a test that keeps it current.
- **Feature docs**: `docs/features/` describes each feature, indexed by `docs/using-the-pages.md`.
- **Profiles page**: the Role focus text no longer calls two-way focus "planned"; it points to `role_focus`.
- Toolkit page: the list of resumes and cover letters scrolls within its own box, companies run from A to Z,
  and letters down the side jump to them.
- **New users**: `toolkit init` no longer crashes on a fresh clone. The sample `CLAUDE.local.md` it copies was
  never committed.
- **Help**: `eligibility --help` prints help instead of failing, and `resume-render --help` names the config section.
- **Toolkit page**: two columns, checks and upkeep as a described list, and run problems set apart when there are any.
  "Render" is now "Generate PDF".
- **Attention dot**: the Files tab (Toolkit on the server) shows a pulsing dot when a file needs you or rows wait to be saved.
- **Command output** lines up in columns, counts errors and warnings, can be copied, and can be resized. Each check and upkeep
  item has an explanation.
- **Edit profile** dialogs name what is being edited: skill, title, location or setting.
- **Demo tour**: the curtain covers the whole page however far you scroll, and the tour card stays on screen.
- **Visual walkthrough** (opt-in): `make walkthrough`, or the `visual-check` label, does the testing guide's browser
  steps with real clicks, screenshots each one and writes a report.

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
