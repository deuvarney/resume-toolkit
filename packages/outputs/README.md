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
- `report` is the day's results as Markdown (`user/jobs/<day>.md`).

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-outputs` 0.0.1 · import `rtk_outputs` · Python >=3.11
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
