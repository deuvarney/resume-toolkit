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
  page toolbar): your skills (with suggestions from skill names seen on saved cards),
  what you don't want (dealbreakers and less-preferred stacks, added by name as
  whole-word patterns; title words that skip a job), scoring, and each source's limits,
  per profile. Every value shows where it comes from (default, `[plugins.*]`, or a
  profile), and changes go either to every profile (`[plugins.<name>]`) or to the
  chosen profile only (`[profiles.<name>.plugins.<plugin>]`). "New profile…" adds one
  that extends another, optionally from the frontend-leaning template. With
  `toolkit.toml` connected (the home folder, shared with the results page's Files, or
  the file itself) "Save" edits it in place: only the changed values, comments and
  layout kept, read back and checked before writing, a dated copy beside it and a
  changelog line first, undo from the toast. What it can't change safely (a table
  written inline, dotted keys) it refuses and shows the TOML snippet instead; not
  connected, copy the snippet. It also builds the `scripts/jobwatch.sh` command for one
  run, and previews how the stack points of the latest day's cards would move. The
  viewer writes `data/settings.js` (each plugin's settings schema, your settings as
  written, profiles, the template, `data/skills.json`'s skill counts), `preferences.html`
  and `shared.js` (the file-access code both pages use) at every publish.
- `report` is the day's results as Markdown (`user/jobs/<day>.md`).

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
