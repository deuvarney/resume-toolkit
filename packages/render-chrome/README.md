# rtk-render-chrome

Renderers: the PDF (printed by headless Google Chrome) and a PNG preview of
page 1 (macOS Quick Look). The PDF renderer reports its page count, and
`resume-render` exits 2 when it isn't exactly one. Needs Google Chrome; its path
is `[plugins.pdf] chrome`.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-render-chrome` 0.0.1 · import `rtk_render_chrome` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/render-chrome`

### Plugins

| Plugin | What it does |
|---|---|
| `renderer.pdf` | PDF via headless Google Chrome, with the page count |
| `renderer.png` | PNG preview of page 1 (macOS Quick Look; makes a PDF first if needed) |

#### `renderer.pdf`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.pdf]
chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
```

#### `renderer.png`

No defaults: set `[plugins.png]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

<!-- end generated -->
