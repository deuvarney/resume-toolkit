# Applications

The application log: marking a job applied, statuses, follow-ups, and the command that tidies the CSV.

**Code:** `packages/outputs/src/rtk_outputs/viewer.html` (Applications tab), `packages/scoring/src/rtk_scoring/applied.py`, `tidy.py`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_applications.py packages/outputs/tests/test_applications_data.py packages/scoring/tests/test_tidy.py
```

## Manual

### The tab (disk, server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Click **Applied** on a job card | It appears under **Applications** (disk: once files are connected) | `viewer_applications::marking_applied_writes_the_connected_log` |
| 2 | Click the All, Active, Interviewing and Closed tiles | The table matches each count | partly: `viewer_redesign::applications_statuses_are_grouped` |
| 3 | Change a status, **Set follow-up**, then reload | Both are still there, and in `reference/applications.csv` | `viewer_applications::applied_page_changes_a_status_in_the_connected_file`, `viewer_applications::follow_up_date_adds_the_column_once_and_keeps_updated` |
| 4 | Set a follow-up date in the past, then filter **Follow-up due** | That row is listed | `viewer_applications::due_filter_count_suggestion_and_calendar_download` |
| 5 | **📅 Due to calendar** | A calendar file that opens with the follow-ups | `viewer_applications::due_filter_count_suggestion_and_calendar_download`, `viewer_applications::ics_text_escapes_folds_and_keeps_uids` |
| 6 | Open the results page again | The applied job's card carries an Applied chip | partly: `scoring::applied_sources_and_staleness` |

### Command line

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run applications` | Row count and any duplicates or odd dates; nothing is written | `tidy::cli_reports_then_writes_with_backup` |
| 2 | Append a copy of a row with its date written `MM/DD/YYYY`, then `uv run applications` | It lists the date fix and the duplicate it would drop | `tidy::safe_fixes`, `tidy::exact_duplicates_drop_but_likely_ones_only_merge_when_asked` |
| 3 | `uv run applications --write` | A dated backup is made, then safe fixes are applied | `tidy::cli_reports_then_writes_with_backup` |
| 4 | `uv run applications --write --merge` | Likely duplicates become one row, after a backup | `tidy::exact_duplicates_drop_but_likely_ones_only_merge_when_asked` |

## Not covered by the automated tests

- Status counts are only as good as the log; nothing checks them against email.

[What it does](../features/applications.md) · [All testing guides](../new-version-testing.md)
