# rtk-render-docx

Renderer: a Word (.docx) copy of a resume or cover letter, for application
sites that ask for Word. It has the same text in the same order as the PDF, but
Word does its own layout, so fitting on one page isn't checked; the PDF stays the
one-page reference. This is the only package with a third-party dependency
(`python-docx`). Add `"docx"` to `[documents] renderers` to use it.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-render-docx` 0.0.1 · import `rtk_render_docx` · Python >=3.11
- **Depends on:** `rtk-core`, `python-docx`
- **Tests:** `uv run pytest packages/render-docx`

### Plugins

| Plugin | What it does |
|---|---|
| `renderer.docx` | Word (.docx) copy via python-docx |

#### `renderer.docx`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.docx]
font = 'Calibri'
size = 10
```

<!-- end generated -->
