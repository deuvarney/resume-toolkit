# What's new

The highlights dialog shown once per version, and the page listing every version.

**Code:** `packages/outputs/src/rtk_outputs/whats-new.js`, `whats-new-shots.js`, `releases.html`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_whats_new.py tests/test_releases.py
```

## Manual

### Disk, server, demo

| # | Do this | Expected result |
|---|---|---|
| 1 | Open the results page in a private window | Disk and server: no dialog on a first visit. Demo: after the welcome closes |
| 2 | Gear menu → **What's new in …** (demo: the Settings page) | A slide per feature with a picture |
| 3 | **Next**, **Back**, the dots and arrow keys; then **Got it** | Slides move; it closes |
| 4 | Turn on the system's reduce motion | No sliding or zooming |
| 5 | Use a browser that saw an earlier version, then reload | The dialog opens once only |
| 6 | **Earlier versions** | Every version, newest first |

![The What's new dialog](whats-new.png)

## Not covered by the automated tests

- Whether the pictures still match the pages: look at them.

[What it does](../features/whats-new.md) · [All testing guides](../new-version-testing.md)
