# rtk-core

The shared contracts every other package builds on. It has no plugins of its own.

- **Plugin API** (`rtk_core.api`): the base classes for each kind of plugin (Source,
  Check, Scorer, Output, Format, Renderer, Linter), the job dict, and the Context
  every plugin receives.
- **Registry** (`rtk_core.plugins`): finds plugins through the `rtk.plugins` entry
  point group and refuses one built for an unsupported plugin API.
- **Config** (`rtk_core.config`): `user/toolkit.toml`, its profiles (with `extends`)
  and `config_version`. **Migrations** (`rtk_core.migrate`) upgrade older layouts.
- **Paths** (`rtk_core.paths`): the private home folder, `user/` or `RESUME_TOOLKIT_HOME`.
- **Helpers** (`rtk_core.util`) and **test helpers** (`rtk_core.testing`: a sandboxed
  context with the sample config).

See VERSIONING.md at the repo root for how the three version numbers here are used.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-core` 0.0.1 · import `rtk_core` · Python >=3.11
- **Depends on:** `rich-argparse`
- **Tests:** `uv run pytest packages/core`

### Commands

- `uv run toolkit`: See installed plugins, check the config, set up a new user, migrate configs, regenerate READMEs.

<!-- end generated -->
