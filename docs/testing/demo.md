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

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run python scripts/build_demo.py` | It ends "cards written" (it reads a few public job boards) | partly: `demo::publish_writes_the_pages_the_days_and_each_run` |
| 2 | `uv run python scripts/build_demo.py --verify demo-site` | No problems reported | `demo::a_good_site_passes_verification`, `demo::verification_names_what_is_wrong` |
| 3 | Open `demo-site/index.html` in a private window | The welcome dialog opens | `demo_welcome::the_welcome_opens_on_the_first_visit_only` |
| 4 | **Tour this page** on every page, including Documents, to the last step | Each step highlights something visible and describes it correctly | partly: `viewer_demo::the_tour_walks_the_page_and_closes`, `demo_preview::the_documents_page_has_its_own_tour_that_points_at_what_is_seen` |
| 5 | Read the welcome dialog and the engineering page | They match what ships; "coming later" items still are | partly: `demo_welcome::every_scene_draws_and_unbuilt_ones_say_so`, `demo_welcome::the_engineering_page_reads_well_in_both_themes` |
| 6 | **Next steps**, **What's real?** and the Storybook link | Each opens what it says | partly: `demo_next::opening_any_step_finishes_it_and_an_open_panel_follows_the_state` |
| 7 | Compare the version's highlights with [demo-mode.md](../demo-mode.md) | Each feature works, or is listed as simulated or unavailable | manual |
| 8 | After the release is tagged, open the deployed demo | The new version, with no console errors | manual |

![The guided tour](tour.png)

## Not covered by the automated tests

- GitHub Pages itself: check the deployed site after a merge.

[What it does](../features/demo.md) · [All testing guides](../new-version-testing.md)
