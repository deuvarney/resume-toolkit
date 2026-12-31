# Demo site

The public demo built from sample data: welcome, tours, simulated features.

**Code:** `scripts/build_demo.py`, `demo/`; what each feature does there is in [demo-mode.md](../demo-mode.md)

## Automated

```
uv run pytest tests/test_demo.py packages/outputs/tests/test_viewer_demo.py packages/outputs/tests/test_demo_welcome.py packages/outputs/tests/test_demo_next.py packages/outputs/tests/test_demo_settings.py packages/outputs/tests/test_demo_preview.py packages/outputs/tests/test_demo_answers.py
```

## Manual

![The demo's welcome dialog](welcome.png)

### Build and walk through

| # | Do this | Expected result |
|---|---|---|
| 1 | `uv run python scripts/build_demo.py` | It ends "cards written" (it reads a few public job boards) |
| 2 | `uv run python scripts/build_demo.py --verify demo-site` | No problems reported |
| 3 | Open `demo-site/index.html` in a private window | The welcome dialog opens |
| 4 | **Tour this page** on every page, including Documents, to the last step | Each step highlights something visible and describes it correctly |
| 5 | Read the welcome dialog and the engineering page | They match what ships; "coming later" items still are |
| 6 | **Next steps**, **What's real?** and the Storybook link | Each opens what it says |
| 7 | Compare the version's highlights with [demo-mode.md](../demo-mode.md) | Each feature works, or is listed as simulated or unavailable |
| 8 | After the release is tagged, open the deployed demo | The new version, with no console errors |

![The guided tour](tour.png)

## Not covered by the automated tests

- GitHub Pages itself: check the deployed site after a merge.

[What it does](../features/demo.md) · [All testing guides](../new-version-testing.md)
