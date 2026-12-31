# Setup, config and privacy

A new user getting from a clone to a working home folder, the config checker, and the guard that keeps private details out of git. Covers disk only; nothing here needs the server or the demo.

**Code:** `packages/core/`, `examples/`, `tests/test_privacy.py`

## Automated

```
uv run pytest packages/core/tests/test_cli.py packages/core/tests/test_core.py packages/core/tests/test_schema.py packages/core/tests/test_settings_help.py packages/core/tests/test_changelog.py packages/eligibility/tests packages/source-kit/tests tests/test_examples.py tests/test_privacy.py tests/test_readmes.py tests/test_release_notes.py tests/test_releases.py tests/test_testing_guide.py
```

## Manual

### First run on a fresh clone

| # | Do this | Expected result |
|---|---|---|
| 1 | Clone into a new folder and run `make sync` | Every package installs into `.venv` |
| 2 | `export RESUME_TOOLKIT_HOME=$(mktemp -d)`, then `uv run toolkit init` | It lists the copied sample files and ends with "Next: edit them". No traceback |
| 3 | `uv run toolkit init` again | It copies nothing and keeps what is there |
| 4 | `uv run toolkit check` | "OK (config_version 1)", then each profile with its sources, checks, scorers and outputs |
| 5 | Add `nonsense = 1` under `[plugins.salary]` in `toolkit.toml`, run `uv run toolkit check`, then remove it | A warning says `nonsense` is not a setting, so it does nothing |
| 6 | `uv run toolkit version` and `uv run toolkit plugins` | The version being released, plugin API and config version; every plugin, with each source's terms |
| 7 | `uv run eligibility --help` and `uv run resume-render --help` | Help text, no traceback |

### Privacy guard

| # | Do this | Expected result |
|---|---|---|
| 1 | With your real home folder, put your email address in any tracked file and run `make privacy` | It fails and names the file. Undo the edit |
| 2 | `git status` after `toolkit init` in the repo's own `user/` | Nothing under `user/` and no `CLAUDE.local.md` is listed |

## Not covered by the automated tests

- A clone on a machine without Chrome or without Python 3.12 installed.

[What it does](../features/setup.md) · [All testing guides](../new-version-testing.md)
