# Toolkit page and server

The server's own page: finding jobs, your documents, reading one form, run problems, checks and upkeep.

**Code:** `packages/server/src/rtk_server/app.py`, `commands.py`, `coverage.py`, `web/toolkit.html`

## Automated

```
uv run pytest packages/server/tests
```

## Manual

### Server

| # | Do this | Expected result |
|---|---|---|
| 1 | `make serve`, then open the printed address | It loads with no connect prompt; the address holds a key |
| 2 | Open the same page without the key in a private window | It is refused |
| 3 | Open **Toolkit** | Find jobs, Resumes and cover letters, Read one application form, Run problems, Checks and Upkeep |
| 4 | Under documents, use **Find a company** and the letters | Base documents first, companies A to Z; the list scrolls in its own box |
| 5 | **Generate PDF**, **Open PDF**, **Edit** and **PNG** on a document | Each does what it says |
| 6 | Run each button under Checks and Upkeep (Check, List, Run, Show) | Output appears in the panel, which can be resized; no traceback |
| 7 | Paste a job link under **Read one application form**, **Read the form** | Same result as `ats fetch` |
| 8 | After a run with errors | **Run problems** lists them, and the tab has an attention dot until seen |
| 9 | Press Ctrl-C in the terminal | The server stops |

## Not covered by the automated tests

- Several browsers or tabs writing at once.

[What it does](../features/toolkit-page.md) · [All testing guides](../new-version-testing.md)
