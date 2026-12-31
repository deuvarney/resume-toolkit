# Results page

The list of jobs: pills, dates, sorting, filters, views, card actions, notes and keyboard shortcuts. Works from disk, from the server and in the demo.

**Code:** `packages/outputs/src/rtk_outputs/viewer.html`, `shared.js`, `shared.css`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer.py packages/outputs/tests/test_viewer_redesign.py packages/outputs/tests/test_viewer_dates.py packages/outputs/tests/test_viewer_views.py packages/outputs/tests/test_viewer_cardtools.py packages/outputs/tests/test_viewer_pagedata.py packages/outputs/tests/test_viewer_prefs.py packages/outputs/tests/test_posted_index.py
```

## Manual

### List, dates and filters

| # | Do this | Expected result |
|---|---|---|
| 1 | Open the results page | Matches grouped by posting date, a score on each card; rejected and outside-the-US sections below |
| 2 | Click each pill (new this run, scored 70+, fully remote, not applied yet, marked interested) | The list narrows to the number on the pill. Click again to clear |
| 3 | Open the date button and pick a range, then **★ Marked, all days** | Jobs from every day in the range; then only marked jobs |
| 4 | Change **Sort** and **Group by**, type a company in the search box | The order and grouping change; only that company remains |
| 5 | Open **Filters**, set a score, salary and level, then **Done** | The list and the address update; **Reset all** restores it |
| 6 | Open **Views**, name the current filters, **Save view**, reset, then pick it | The filters come back |
| 7 | Open **Companies** | Companies with their job counts |

![The results page](jobs.png)

### One card

| # | Do this | Expected result |
|---|---|---|
| 1 | Click **Description**, then **Note** and type, then **☆ Interested**, then reload | The posting text showed; the note and mark are still there |
| 2 | Click **Skip** on a card, then clear the filters | It is hidden from the default view |
| 3 | Open **More actions** | Saved posting, Compare, Copy tailoring request, research links, Snooze company… |
| 4 | Choose **Compare** on two cards | They are shown side by side with differing rows highlighted |
| 5 | **Snooze company…** | Its jobs are hidden for the time chosen |
| 6 | Press `?`, then `j`, `k`, `n` and `Esc` | The shortcut list; the next and previous job; a note box; it closes |

## Not covered by the automated tests

- Very large days (performance, #125).

[What it does](../features/results.md) · [All testing guides](../new-version-testing.md)
