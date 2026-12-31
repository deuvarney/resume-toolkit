# Look, keyboard and accessibility

Checks that apply to every page, in all three entry points.

**Code:** `packages/outputs/src/rtk_outputs/shared.css`, each page

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_a11y.py
```

## Manual

### Every page

| # | Do this | Expected result |
|---|---|---|
| 1 | Look at each page at desktop and tablet width | Nothing overlaps, is cut off or scrolls sideways |
| 2 | Switch the theme between System, Light and Dark | Text stays readable, dialogs included |
| 3 | Tab through a page, open a dialog, press Escape | Focus is always visible; the dialog closes and focus returns |
| 4 | Keep the console open | No errors |

## Not covered by the automated tests

- Screen readers (#216).

[What it does](../features/look-and-access.md) · [All testing guides](../new-version-testing.md)
