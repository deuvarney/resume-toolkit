# Applications

Your application log, `reference/applications.csv`, as a table: the **Applications** tab of the results page.

- **Applied** on a job card adds a row.
- Tiles filter by All, Active, Interviewing and Closed.
- Change a status, set a follow-up date and add stages; **📅** makes a calendar file of what is due.
- Cards of companies you applied to carry an **Applied** chip and lose a few points (`[plugins.applied]`).

Columns are `company,role,salary,applied,updated,status,url`, with optional `follow_up` and `stages`.

## Tidy the log

```
uv run applications                  # report duplicates, odd dates and garbled cells
uv run applications --write          # fix the safe ones, after a backup
uv run applications --write --merge  # also merge likely duplicates
```

## Limits

Statuses are what you record. Nothing reads your email (#115), and history is shown only briefly (#211).

---
[How to test it](../testing/applications.md) · [All features](../using-the-pages.md)
