# rtk-outputs

Job watcher outputs:

- `viewer` is the results page (`user/jobs/index.html`): a slim toolbar (search,
  sort, removable chips for active filters) with the full filter set in a dialog,
  stat tiles that double as quick filters, compact cards (your skills highlighted,
  the score's reasons inline, same-company roles grouped), per-job marks
  (interested / skip / applied) with a "Marked, all days" view, an "applications to log" queue that copies
  every applied job's `applications.csv` row at once, a Companies dialog (ratings,
  layoff notices, research links, a rating request to copy), its own tooltips, a
  copy button for a tailoring request, "Prepare application" (copies the
  `uv run ats fetch` command, the saved posting path and a tailoring request;
  fetches nothing), private notes on a card, snoozing a company for a while,
  keyboard shortcuts (`?` lists them), a day picker, and live progress during a
  run. Filters are kept in the URL hash and in localStorage; marks, notes and
  snoozes in localStorage only (export/import in the Filters dialog). The page
  reads local data files only. Its template is `viewer.html` in this package; to use your own, set
  `[plugins.viewer] template`.
- **Connected files** (the "Files" dialog): in Chrome or Edge the page can write your
  CSVs itself through the browser's File System Access API (no server). Connect the
  home folder (`user/`, recommended: every file at its configured path, a missing one
  created with its header, and a dated copy `<name>.bak-YYYYMMDD` beside a file before
  its first change each day) or pick single files. Writes only append rows or replace
  one row, never touch other bytes, refuse a file whose header isn't the expected one
  (the log may also have the optional `follow_up` and `stages` columns),
  and can be undone from the toast; the last 20 versions of each file also stay in the
  browser ("Download backup"). Not connected, permission refused, or another browser:
  the To save copy-and-paste flow, as before (the dialog says which mode it's in).
- **Applied page** ("📋 Applications" in the Day menu): every row of the application
  log, sortable, filtered by status, age and "needs follow-up" (the `applied` scorer's
  staleness rules, counted from the last update). Change a status (sets `updated`) or
  edit role, salary and link: written to the connected log, or queued in To save.
  Without a connected file it shows `data/applications.js`, a snapshot the viewer
  writes at every publish. Marking a card applied checks the log first and says
  "Already logged on <date>" instead of adding a duplicate ("Add anyway" for a real
  re-application).
  **Follow-ups:** a "Follow up" date per row (suggested from the same staleness rules),
  a "Follow-up due" filter and count, and calendar reminders (`.ics`, one row or every
  due one) made in the page. **Interview stages:** screen, technical, onsite, offer or
  other, each with a date and a short note, shown as a small timeline on the row;
  adding the latest stage moves the status along (Interviewing / Offer) and sets
  `updated`. Both live in optional log columns, `follow_up` and
  `stages` (`screen:2026-01-05; technical:2026-01-12:note`), added to the header the
  first time a row uses them; older logs without them load and are written as they are.
- **Preferences page** (`user/jobs/preferences.html`, "Preferences" in the results
  page toolbar), in sections with a side navigation (Profile, Skills, Unwanted,
  Scoring, Role focus, Sources, Tracking, Advanced), a settings search and a "Changed
  only" filter: your skills (with suggestions from skill names seen on saved cards),
  what you don't want (dealbreakers and less-preferred stacks, added by name as
  whole-word patterns; title words that skip a job), scoring, role focus (title
  bonuses, levels, industries, the backend deduction), each source's limits, and
  tracking, per profile. Plumbing (URLs, files, caches, back-off) sits under each
  part's Advanced. Every value carries a coloured, labelled badge for where it comes
  from (default, `[plugins.*]`, a profile, unsaved, a problem; legend in the nav) and an
  ⓘ tooltip with its help; changes go either to every profile (`[plugins.<name>]`) or
  to the chosen profile only (`[profiles.<name>.plugins.<plugin>]`). Every pattern
  setting has a **Test** button: a tester that runs the Python pattern in the page
  (leading `(?i)`-style flags and `(?P<name>…)` translated, what JavaScript can't run
  the same way said), highlights matches in your own text and counts matches in your
  saved jobs' titles or posting text, and can write the pattern back. "New profile…"
  starts from a template: Blank, Frontend-leaning, Full-stack balanced,
  Backend-leaning, Platform / DevOps, Data / ML or Mobile (none touch your skills).
  Unsaved changes show in a bar at the bottom; **Review & save** (or Cmd/Ctrl+S) lists
  each change with where it goes and what it adds or removes, with an editable
  changelog line. With `toolkit.toml` connected (the home folder, shared with the
  results page's Files, or the file itself) it edits the file in place: only the
  changed values, comments and layout kept, read back and checked before writing, a
  dated copy beside it and the changelog line first, undo from the toast. What it
  can't change safely (a table written inline, dotted keys) it refuses and shows the
  TOML snippet instead; not connected, copy the snippet. It also builds the
  `scripts/jobwatch.sh` command for one run, and previews how the stack points of the
  latest day's cards would move. The viewer writes `data/settings.js` (each plugin's
  settings schema, your settings as written, profiles, the templates,
  `data/skills.json`'s skill counts), `preferences.html`, `shared.js` (the
  file-access code both pages use) and `shared.css` (their shared look: tokens, buttons,
  badges, tooltips, dialogs) at every publish.
- The results page has tabs Jobs · Applications · Files · Preferences. Its date
  calendar picks a day, a range (`#from..to`) or several days (`#a,b,c`), with a dot
  on each date that has data. The Files page (`#files`) lists every file the pages
  read or write (the application log, ratings, layoffs, page data, `toolkit.toml`) with
  its connection, last read and written times, header check and backups (Download,
  Restore after a confirmation and a backup of the current text).
- `report` is the day's results as Markdown (`user/jobs/<day>.md`).

### Accessibility

- **Theme:** System (follows the computer), Light or Dark, from the switch in the top
  bar of every page; kept per browser (`localStorage` `rtk.theme`, not in the page
  data file, since a display choice can differ per device). With storage blocked the
  pages follow the system.
- **Keyboard:** a "Skip to …" link first on each page; every action has a button, and
  the single-key shortcuts (`?` lists them: `/` search, `j`/`k` move, `o` open, `i`/`s`
  interested, `x` skip, `a` applied, `n` note, `p` prepare, `t` tailoring request,
  `d` description, `f`/`c`/`l` filters / companies / to save) never fire while typing
  or with a dialog open. They can clash with a screen reader's own keys, so the `?`
  dialog has a switch to turn them off (saved in this browser).
- **Dialogs** take focus (the first control, not Close), keep it inside, close on
  Escape and give focus back to what opened them. Menus (More, snooze, research) open
  from their button, move with Up/Down/Home/End and close on Escape. The calendar is a
  grid: arrows move by day and week, Page Up/Down by month, Enter/Space pick, each day
  reads its date and job count.
- **Meaning without colour or hover:** skill chips say "your skill", "a stack you
  lack" or "flagged in your config" to screen readers (and lacking / flagged ones show
  ✗ / ⚑); origin badges and status pills carry words; tooltips also open on keyboard
  focus and close with Escape.
- **Announcements:** toasts are a polite live region; during a live run only the phase
  changes and the end are announced, not every count.
- **Motion:** with "reduce motion" on, animations and transitions are off.
- Tests: `packages/outputs/tests/test_viewer_a11y.py` runs axe-core (vendored in
  `tests/vendor/`, tests only) on every page, dialog, menu and the calendar, in both
  themes, and fails on serious or critical findings.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-outputs` 0.0.2 · import `rtk_outputs` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/outputs`

### Plugins

| Plugin | What it does |
|---|---|
| `output.viewer` | Results page with filters, live progress during a run, day picker |
| `output.report` | Markdown report of the day's matches, rejections and errors |

#### `output.viewer`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.viewer]
template = ''
```

#### `output.report`

No defaults: set `[plugins.report]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

<!-- end generated -->
