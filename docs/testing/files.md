# Files and page data

Connecting your files to a page opened from disk, saving marks and notes, backups and restore.

**Code:** `packages/outputs/src/rtk_outputs/shared.js`, `viewer.html` (Files tab), `packages/server/src/rtk_server/files.py`, `web/server.js`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_pagedata.py packages/outputs/tests/test_viewer_applications.py packages/server/tests/test_server.py
```

## Manual

### Disk, in real Chrome

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Make a **copy** of a sample home, open its `jobs/index.html`, open **Files**, **Connect folder…** and pick it | Chrome asks for permission; each file shows "Connected" with a header check | partly: `viewer_redesign::files_page_lists_every_file_with_its_status` |
| 2 | Change a status on the Applications tab | The CSV changes and a dated backup is listed | `viewer_applications::applied_page_changes_a_status_in_the_connected_file` |
| 3 | Save a setting on the Profiles page | `toolkit.toml` changes only in those lines; `uv run toolkit check` passes | `viewer_prefs::save_writes_only_the_changes_with_backup_changelog_and_undo` |
| 4 | Add a note, open the page in a second browser profile and connect the same folder | `jobs/marks.json` is written and the note shows | partly: `viewer_pagedata::folder_connected_saves_changes_to_marks_json_with_a_backup`, `viewer_pagedata::opening_merges_the_file_and_this_browser` |
| 5 | **Restore…** on a backup | It asks first, backs up the current text, then restores | `viewer_redesign::restore_asks_first_then_backs_up_the_current_text` |
| 6 | Quit and reopen Chrome | The page asks for access again and keeps working | manual |
| 7 | Add a row to a layoff file and reload | The warning appears on the matching card | manual |
| 8 | Watch the browser console throughout | No errors | manual |

### Server and demo

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | On the server, open the results page, then **Profiles** | There is no Files tab (files are already connected, with no picker); Profiles says "toolkit.toml connected" | `server::the_results_page_is_connected_and_writes_the_log_with_a_backup` |
| 2 | Open **Files** in the demo | The pretend folder is connected; nothing is written to your disk | `viewer_demo::files_page_connects_the_pretend_folder_and_writes_to_it` |

## Not covered by the automated tests

- Chrome's real pickers and permission prompts: the tests use a stand-in (#96).
- Screen reader behaviour (#216).

[What it does](../features/files.md) · [All testing guides](../new-version-testing.md)
