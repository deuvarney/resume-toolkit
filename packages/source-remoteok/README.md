# rtk-source-remoteok

Job source `remoteok`: Remote OK's public API (`https://remoteok.com/api`, optionally by tag). One
request per run returns the listed jobs with descriptions. Its terms ask for a
link back to the Remote OK listing and naming Remote OK as the source (cards do
both) and no use of its logo; robots.txt asks for a 1 s crawl delay (the floor).
Its tags are broad ("dev", "digital nomad"), so they're used only for the
`keywords` filter, not as top skills; the skills scorer finds your skills in the
description instead.

It takes the run's shared filters (`[jobwatch.filters]`; see
docs/writing-a-source.md): `days`, `location` and `keywords` are applied by the
source, `workplace` and `max_jobs` by the engine.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-remoteok` 0.0.1 · import `rtk_source_remoteok` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-source-kit`
- **Tests:** `uv run pytest packages/source-remoteok`

### Plugins

| Plugin | What it does |
|---|---|
| `source.remoteok` | Remote OK remote jobs (public API: one request per run) |

#### `source.remoteok`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.remoteok]
tag = 'dev'
max_requests = 2
delay_seconds = [2.0, 4.0]
cache_hours = 3
```

<!-- end generated -->
