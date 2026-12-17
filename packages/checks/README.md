# rtk-checks

Job checks that decide which jobs are candidates and which are rejected:

- `title` keeps titles with an area word and a role word, and drops excluded ones.
- `us_location` sends jobs outside the US to their own section (listed, not checked).
- `stack` reads the posting's *required* section: a stack you lack rejects the
  job, unless it's marked optional or offered alongside one of your languages, in
  which case it only warns. It also flags mentions and marks "less preferred" stacks.

All patterns are settings in `user/toolkit.toml`; this package holds only the logic.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-checks` 0.0.1 · import `rtk_checks` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/checks`

### Plugins

| Plugin | What it does |
|---|---|
| `check.title` | Keeps jobs whose title has an area word and a role word and no excluded word |
| `check.us_location` | Sends jobs outside the US to their own section (listed, not checked) |
| `check.stack` | Rejects jobs whose required section needs a stack you lack; warns, flags, marks less preferred |

#### `check.title`

No defaults: set `[plugins.title]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `check.us_location`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.us_location]
us_patterns = ['\b(USA|US|United States)\b', '\bU\.S\.(A\.?)?', '(?i)\d+ Locations']
```

#### `check.stack`

No defaults: set `[plugins.stack]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

<!-- end generated -->
