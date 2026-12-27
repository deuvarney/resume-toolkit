# rtk-source-jobicy

Job source `jobicy`: Jobicy's public jobs API (`https://jobicy.com/api/jobs`), no
key needed. One request per run returns up to 100 jobs from the last 7 days with
their descriptions; `geo=usa` when the run asks for US jobs, the configured
`industry`, and the run's `keywords` as Jobicy's `tag` search. Its terms ask that
listings credit Jobicy with a link to the source and never be presented as your
own (cards link to the Jobicy listing and name it), and that closed jobs be
marked unavailable. Requests are at least 2 s apart.

It takes the run's shared filters (`[jobwatch.filters]`; see
docs/writing-a-source.md): `days`, `location` and `keywords` are applied by the
source, `workplace` and `max_jobs` by the engine.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-jobicy` 0.0.1 · import `rtk_source_jobicy` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-source-kit`
- **Tests:** `uv run pytest packages/source-jobicy`

### Plugins

| Plugin | What it does |
|---|---|
| `source.jobicy` | Jobicy remote jobs (public API: one request per run, last 7 days) |

#### `source.jobicy`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.jobicy]
industry = 'engineering'
count = 100
pages = 1
max_requests = 3
delay_seconds = [2.0, 4.0]
cache_hours = 2
```

<!-- end generated -->
