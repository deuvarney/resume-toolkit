# rtk-documents

The document engine: parses a resume or cover letter written in the
plain-text format from CLAUDE.md, builds its page with a format plugin, writes
it with renderer plugins, and checks it with linter plugins (the resume checker).
Which format, renderers and linters run is set in `[documents]` of `user/toolkit.toml`.

It ships the `html` and `markdown` renderers (the Markdown copy of a resume is
generated, not written by hand) and five linters that turn the CLAUDE.md resume
rules into code: structure, length budgets, wording, varied opening verbs, and
short last lines. Format budgets come from the format plugin (see `rtk-format-classic`).

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-documents` 0.0.2 · import `rtk_documents` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/documents`

### Plugins

| Plugin | What it does |
|---|---|
| `renderer.html` | The HTML page (open in Chrome: editable, with a live fits/over badge) |
| `renderer.markdown` | Markdown copy of a resume (headings for sections and roles, - bullets) |
| `linter.structure` | Fixed structure: sections, bullets per role, skills lines, ALL CAPS dates |
| `linter.length` | Character budgets per section, bullet and the whole page |
| `linter.wording` | Filler intensifiers and shared-credit phrases |
| `linter.opening_verbs` | Every bullet in a role starts with a different verb |
| `linter.tails` | Bullets that spill 1-3 words onto their last line (estimate: ~115 chars per line) |

#### `renderer.html`

No defaults: set `[plugins.html]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `renderer.markdown`

No defaults: set `[plugins.markdown]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `linter.structure`

No defaults: set `[plugins.structure]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `linter.length`

No defaults: set `[plugins.length]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `linter.wording`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.wording]
banned = [
  'significantly', 'sophisticated', 'rigorously', 'seamlessly', 'elegant',
  'comprehensive', 'mission-critical', 'cutting-edge', 'robust', 'diverse', 'numerous',
  'essential'
]
shared_credit = ['co-designed', 'co-wrote', 'helped with', 'contributed to']
```

#### `linter.opening_verbs`

No defaults: set `[plugins.opening_verbs]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `linter.tails`

No defaults: set `[plugins.tails]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

### Commands

- `uv run resume-render`: Render a resume or cover letter .txt with your format and renderers, then run the resume checker.
- `uv run resume-lint`: Check a resume .txt against its format's rules and print every section's length against its budget.
- `uv run resume-rules`: List resume and cover letter profiles, show one, or choose one for a document.

<!-- end generated -->
