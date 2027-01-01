# Results page

The list of jobs: pills, dates, sorting, filters, views, card actions, notes and keyboard shortcuts. Works from disk, from the server and in the demo.

**Code:** `packages/outputs/src/rtk_outputs/viewer.html`, `shared.js`, `shared.css`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer.py packages/outputs/tests/test_viewer_redesign.py packages/outputs/tests/test_viewer_dates.py packages/outputs/tests/test_viewer_views.py packages/outputs/tests/test_viewer_cardtools.py packages/outputs/tests/test_viewer_pagedata.py packages/outputs/tests/test_viewer_prefs.py packages/outputs/tests/test_posted_index.py
```

## Manual

### List, dates and filters

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Open the results page | Matches grouped by posting date, a score on each card; rejected and outside-the-US sections below | `viewer::renders_cards_sorted_by_score`, `viewer_dates::group_by_posting_date_files_jobs_under_the_day_posted` |
| 2 | Click each pill (new this run, scored 70+, fully remote, not applied yet, marked interested) | The list narrows to the number on the pill. Click again to clear | manual |
| 3 | Open the date button and pick a range, then **★ Marked, all days** | Jobs from every day in the range; then only marked jobs | partly: `viewer_dates::range_by_found_and_by_posted`, `viewer_redesign::calendar_keyboard_presets_and_escape` |
| 4 | Change **Sort** and **Group by**, type a company in the search box | The order and grouping change; only that company remains | partly: `viewer_dates::sort_posted_and_found_with_undated_last` |
| 5 | Open **Filters**, set a score, salary and level, then **Done** | The list and the address update; **Reset all** restores it | partly: `viewer_dates::within_filter_by_found_date` |
| 6 | Open **Views**, name the current filters, **Save view**, reset, then pick it | The filters come back | `viewer_views::views_save_apply_rename_reorder_delete` |
| 7 | Open **Companies** | Companies with their job counts | manual |

![The results page](jobs.png)

### One card

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Click **Description**, then **Note**, type and **Save**, then **☆ Interested**, then reload | The posting text showed; the note and mark are still there | partly: `viewer_cardtools::note_add_search_edit_clear`, `viewer_redesign::description_button_toggles_the_description` |
| 2 | Click **Skip** on a card, then clear the filters | It is hidden from the default view | manual |
| 3 | Open **More actions** | Saved posting, Compare, Copy tailoring request, research links, Snooze company… | `viewer_redesign::card_has_labeled_actions_and_a_more_menu`, `viewer_a11y::more_menu_keyboard_escape_and_arrows` |
| 4 | Choose **Compare** on two cards | They are shown side by side with differing rows highlighted | `viewer_views::compare_two_jobs_side_by_side` |
| 5 | **Snooze company…** | Its jobs are hidden for the time chosen | `viewer_cardtools::snooze_from_the_card_and_unsnooze_in_companies` |
| 6 | Press `?`, then `j`, `k`, `n` and `Esc` | The shortcut list; the next and previous job; a note box; it closes | partly: `viewer_cardtools::shortcut_list_and_no_shortcuts_while_typing` |
| 7 | Open the page after a run whose jobs were all posted before today (just after midnight) | Today shows them, and the heading says none were posted on it | `viewer_dates::the_latest_day_shows_its_finds_when_none_were_posted_that_day` |

## Not covered by the automated tests

- Very large days (performance, #125).

[What it does](../features/results.md) · [All testing guides](../new-version-testing.md)
