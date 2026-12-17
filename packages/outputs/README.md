# rtk-outputs

Job watcher outputs:

- `viewer` is the results page (`user/jobs/index.html`) with filters, a salary
  slider, a day picker, and live progress during a run. The page reads local data
  files only. Its template is `viewer.html` in this package; to use your own, set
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
