# rtk-source-himalayas

Job source `himalayas`: Himalayas' public jobs API (`https://himalayas.app/jobs/api/search`): one search
per keyword (the run's `keywords` filter, or this source's own `keywords`),
`country=US` when the run asks for US jobs, newest first (`sort = "recent"`;
Himalayas' default is relevance, which puts weeks-old jobs first), 20 jobs a
page. Its API terms allow personal integrations without asking, on condition
that Apply uses the `applicationLink` the API supplies, unchanged (cards and
`apply_url` both use it), that jobs link to Himalayas, and that they aren't
passed on to other boards.

It takes the run's shared filters (`[jobwatch.filters]`; see
docs/writing-a-source.md): `days`, `location` and `keywords` are applied by the
source, `workplace` and `max_jobs` by the engine.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-himalayas` 0.0.1 · import `rtk_source_himalayas` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-source-kit`
- **Tests:** `uv run pytest packages/source-himalayas`

### Plugins

| Plugin | What it does |
|---|---|
| `source.himalayas` | Himalayas remote jobs (public API: search by keyword and country, 20 a page) |

#### `source.himalayas`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.himalayas]
keywords = ['software engineer']
pages_per_keyword = 2
sort = 'recent'
seniority = []
max_requests = 10
delay_seconds = [3.0, 6.0]
cache_hours = 3
```

<!-- end generated -->
