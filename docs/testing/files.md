# Files and page data

Connecting your files to a page opened from disk, saving marks and notes, backups and restore.

**Code:** `packages/outputs/src/rtk_outputs/shared.js`, `viewer.html` (Files tab), `packages/server/src/rtk_server/files.py`, `web/server.js`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_pagedata.py packages/outputs/tests/test_viewer_applications.py packages/server/tests/test_server.py
```

## Manual

### Disk, in real Chrome

| # | Do this | Expected result |
|---|---|---|
| 1 | Make a **copy** of a sample home, open its `jobs/index.html`, open **Files**, **Connect folder…** and pick it | Chrome asks for permission; each file shows "Connected" with a header check |
| 2 | Change a status on the Applications tab | The CSV changes and a dated backup is listed |
| 3 | Save a setting on the Profiles page | `toolkit.toml` changes only in those lines; `uv run toolkit check` passes |
| 4 | Add a note, open the page in a second browser profile and connect the same folder | `jobs/marks.json` is written and the note shows |
| 5 | **Restore…** on a backup | It asks first, backs up the current text, then restores |
| 6 | Quit and reopen Chrome | The page asks for access again and keeps working |
| 7 | Add a row to a layoff file and reload | The warning appears on the matching card |
| 8 | Watch the browser console throughout | No errors |

### Server and demo

| # | Do this | Expected result |
|---|---|---|
| 1 | Open **Files** on the server | Files are already connected, with no picker |
| 2 | Open **Files** in the demo | The pretend folder is connected; nothing is written to your disk |

## Not covered by the automated tests

- Chrome's real pickers and permission prompts: the tests use a stand-in (#96).
- Screen reader behaviour (#216).

[What it does](../features/files.md) · [All testing guides](../new-version-testing.md)
