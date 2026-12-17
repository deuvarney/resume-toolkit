# rtk-source-boards

Job source: company job boards on Greenhouse, Ashby and Lever, read
through their public feeds (the JSON the boards' own pages load; no login).

List the boards to read in `[plugins.boards] boards` as `<platform>:<board>`.
Each board is one "page" of a run. Job IDs are `<platform>:<board>:<id>`, so they
never collide with another source's. Locations are read as US or not from the
board's own text. Descriptions keep their headings, so the stack check can find
the required section. When the same job is also found by another source, the
engine links the two cards ("Also on").

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-boards` 0.0.1 · import `rtk_source_boards` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-ats`, `rtk-eligibility`
- **Tests:** `uv run pytest packages/source-boards`

### Plugins

| Plugin | What it does |
|---|---|
| `source.boards` | Company job boards on Greenhouse, Ashby and Lever (public feeds) |

#### `source.boards`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.boards]
boards = []
max_requests = 120
delay_seconds = [1.5, 3.0]
cache_days = 1

[plugins.boards.names]
```

<!-- end generated -->
