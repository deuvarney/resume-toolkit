# rtk-source-remotive

Job source `remotive`: Remotive's public API (`https://remotive.com/api/remote-jobs`). One request
per run returns every listed job with its description; the source keeps the
configured categories. Remotive asks for at most about 4 requests a day and
blocks more than ~2 a minute, so the response is cached for at least 6 hours and
requests are at least 30 s apart; neither can be lowered in the config. Its jobs
appear 24 hours after posting, so the `days` filter allows one extra day.
Cards link to the Remotive listing and name Remotive as the source, as its terms ask.

It takes the run's shared filters (`[jobwatch.filters]`; see
docs/writing-a-source.md): `days`, `location` and `keywords` are applied by the
source, `workplace` and `max_jobs` by the engine.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-remotive` 0.0.1 · import `rtk_source_remotive` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-source-kit`
- **Tests:** `uv run pytest packages/source-remotive`

### Plugins

| Plugin | What it does |
|---|---|
| `source.remotive` | Remotive remote jobs (public API: one request per run, cached 6 h or more) |

#### `source.remotive`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.remotive]
categories = ['Software Development']
max_requests = 2
delay_seconds = [30.0, 40.0]
cache_hours = 6
```

<!-- end generated -->
