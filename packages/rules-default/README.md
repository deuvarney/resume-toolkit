# rtk-rules-default

Rules: resume and cover letter profiles to start from. It is written the way an outside plugin would be: it depends
only on `rtk-core`, and supplies data (`src/rtk_rules_default/profiles.toml`) through the `rules` plugin kind.

A plugin of your own is a `RuleSet` subclass with a `profiles()` method and an entry point `rules.<name>`. Its
profiles appear as `<name>/<slug>`, labeled with the plugin they came from. Yours, saved from the document editor,
are `mine/<slug>` in `<home>/rules/`.

Resume page layouts (`layouts.toml`) come the same way, from a `layouts()` method: each is a set of design
settings, shown as a card on the editor's Layout tab.

```
uv run resume-rules list
uv run resume-rules show default/ats-plain
uv run resume-rules use tailored/Acme/Resume_Acme.txt default/senior-two-page
```

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-rules-default` 0.0.2 · import `rtk_rules_default` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/rules-default`

### Plugins

| Plugin | What it does |
|---|---|
| `rules.default` | Resume and cover letter profiles to start from |

#### `rules.default`

No defaults: set `[plugins.default]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

<!-- end generated -->
