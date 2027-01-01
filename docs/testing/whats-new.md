# What's new

The highlights dialog shown once per version, and the page listing every version.

**Code:** `packages/outputs/src/rtk_outputs/whats-new.js`, `whats-new-shots.js`, `releases.html`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_whats_new.py tests/test_releases.py
```

## Manual

### Disk, server, demo

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Open the results page in a private window | Disk and server: no dialog on a first visit. Demo: after the welcome closes | `viewer_whats_new::a_first_visit_or_a_seen_version_is_left_alone` |
| 2 | Gear menu → **What's new in …** (demo: the Settings page) | A slide per feature with a picture | manual |
| 3 | **Next**, **Back**, the dots and arrow keys; then **Got it** | Slides move; it closes | partly: `viewer_whats_new::someone_who_used_the_pages_sees_it_once` |
| 4 | Turn on the system's reduce motion | No sliding or zooming | manual |
| 5 | Use a browser that saw an earlier version, then reload | The dialog opens once only | `viewer_whats_new::someone_who_used_the_pages_sees_it_once`, `viewer_whats_new::it_comes_back_when_the_highlights_change` |
| 6 | **Earlier versions** | Every version, newest first | `viewer_whats_new::releases_page_lists_every_version` |

![The What's new dialog](whats-new.png)

## Not covered by the automated tests

- Whether the pictures still match the pages: look at them.

[What it does](../features/whats-new.md) · [All testing guides](../new-version-testing.md)
