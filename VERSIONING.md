# Versioning and supported versions

Four things carry a version. Each answers a different question.

| What | Where | Question it answers | Today |
|---|---|---|---|
| **Package version** | every `packages/*/pyproject.toml`, `rtk_core.__version__` | which code is this? | `0.0.3`, all packages together |
| **Plugin API** | `rtk_core.PLUGIN_API`; each plugin's `api = N` | will this plugin work with this core? | `1` |
| **Config version** | `config_version` in `user/toolkit.toml`; `rtk_core.CONFIG_VERSION` | can this code read my config? | `1` |
| **Python** | `requires-python` in each `pyproject.toml` | which interpreters are supported? | `>=3.11` (3.12 tested) |

`uv run toolkit version` prints all of them.

## Package versions: lockstep

All packages share one version and move together. This is a monorepo of
packages that are developed and released together, so one number is enough and
avoids a compatibility matrix. Bump it with every change worth noting in
`CHANGELOG.md`:

- **0.0.x**: early development, starting at 0.0.1. Bump the patch number for
  each change worth a changelog entry; anything may still change.
- **0.x**: once the plugin API and config layout have settled; anything may
  still change between minor versions (pre-1.0).
- Once someone else depends on it: semver. Patch = fixes, minor = additions,
  major = something a user or plugin must change.

Changelog entries are written as fragments in `changes/` (see `changes/README.md`),
one file per change, and collected into `CHANGELOG.md` at release time with
`uv run toolkit changelog --collect`.
The release commit removes the fragments it collected, so its message needs `[skip changelog]` to pass CI's
fragment check.

Independent per-package versions only become worth it if packages are
published separately (e.g. one plugin on PyPI). Until then, lockstep.

## Plugin API: the real compatibility contract

`rtk_core.api` defines the plugin interfaces (Source, Check, Scorer, Output,
Format, Renderer, Linter, and what's in a job dict). A plugin declares which
version it targets; the registry refuses one the core doesn't support, with a
clear message, instead of failing halfway through a run.

- **Additions don't bump it.** A new optional method with a default, a new job
  field, a new plugin kind.
- **Breaking changes do.** Renaming or removing a method or field, changing a
  signature or what a method must return. Bump `PLUGIN_API`, and keep the old
  number in `SUPPORTED_PLUGIN_APIS` for one release with a shim if that's practical.

### Plugins kept outside this repo

A plugin loaded through `plugin_dirs` (a private job source, say) has its own
package version and changelog, independent of the toolkit's lockstep version.
It declares `api = N`; `uv run toolkit plugins` shows its version and API next to
the built-in ones. Its changelog notes which plugin API and toolkit version it
was tested with. For sources, a change in the shape of job IDs is worth a
changelog line: already-seen jobs would look new. Guide:
[docs/writing-a-source.md](docs/writing-a-source.md).

Recent additions that kept plugin API 1: `Source.handles`, `Source.terms`,
`Source.use_filters()` / `Source.filters` (the shared `Filters`), the job field
`repost_of`, and the card field `same_text`.

## Config version: migrations, never silent breakage

`user/toolkit.toml` starts with `config_version`. If the layout changes (a
section renamed or split, a setting moved between plugins):

1. bump `CONFIG_VERSION`;
2. add a step to `rtk_core/migrate.py` that upgrades the previous version;
3. a config with the old number gets a message saying to run `uv run toolkit migrate`.

Adding a new optional setting (with a default) does **not** change the version.

Version 0 was the pre-plugin `jobwatch_rules.toml`; `toolkit migrate` turns it
into version 1 (that's how `user/toolkit.toml` was made).

## Saved data

Day results (`jobs/YYYY-MM-DD.json`), `seen.json`, saved postings and the page
data aren't versioned yet: their layout hasn't changed incompatibly. Old day
files still load (missing fields have defaults, e.g. a job without `source` is
from `[jobwatch] default_source`). Before the first incompatible change, add a `schema` number to
the day file and a loader step for older ones, the same way as the config.

## Python

`requires-python = ">=3.11"` (the code needs `tomllib`). Only 3.12 is
installed here, so 3.12 is what the tests run on. To check another version
(uv downloads it if needed):

```
uv run --python 3.11 pytest
uv run --python 3.13 pytest
```

When one of those is part of the routine (or a CI job runs them), list it as
tested here.

## Dependencies

`uv.lock` pins every dependency; `exclude-newer` in the root `pyproject.toml`
ignores releases under two weeks old. Bump that date and run `uv lock` to take
updates, then run the tests.
