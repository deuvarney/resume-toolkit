# Applications

The application log: marking a job applied, statuses, follow-ups, and the command that tidies the CSV.

**Code:** `packages/outputs/src/rtk_outputs/viewer.html` (Applications tab), `packages/scoring/src/rtk_scoring/applied.py`, `tidy.py`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_applications.py packages/outputs/tests/test_applications_data.py packages/scoring/tests/test_tidy.py
```

## Manual

### The tab (disk, server, demo)

| # | Do this | Expected result |
|---|---|---|
| 1 | Click **Applied** on a job card | It appears under **Applications** (disk: once files are connected) |
| 2 | Click the All, Active, Interviewing and Closed tiles | The table matches each count |
| 3 | Change a status, **Set follow-up**, then reload | Both are still there, and in `reference/applications.csv` |
| 4 | Set a follow-up date in the past, then filter **Follow-up due** | That row is listed |
| 5 | **📅 Due to calendar** | A calendar file that opens with the follow-ups |
| 6 | Open the results page again | The applied job's card carries an Applied chip |

### Command line

| # | Do this | Expected result |
|---|---|---|
| 1 | `uv run applications` | Row count and any duplicates or odd dates; nothing is written |
| 2 | Append a copy of a row with its date written `MM/DD/YYYY`, then `uv run applications` | It lists the date fix and the duplicate it would drop |
| 3 | `uv run applications --write` | A dated backup is made, then safe fixes are applied |
| 4 | `uv run applications --write --merge` | Likely duplicates become one row, after a backup |

## Not covered by the automated tests

- Status counts are only as good as the log; nothing checks them against email.

[What it does](../features/applications.md) · [All testing guides](../new-version-testing.md)
