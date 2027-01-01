# Toolkit page and server

The server's own page: finding jobs, your documents, reading one form, run problems, checks and upkeep.

**Code:** `packages/server/src/rtk_server/app.py`, `commands.py`, `coverage.py`, `web/toolkit.html`

## Automated

```
uv run pytest packages/server/tests
```

## Manual

### Server

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `make serve`, then open the printed address | It loads with no connect prompt; the address holds a key | `server::only_the_key_from_the_printed_address_gets_in`, `server::the_toolkit_page_shows_a_command_and_starts_the_next` |
| 2 | Open the same page without the key in a private window | It is refused | `server::only_the_key_from_the_printed_address_gets_in` |
| 3 | Open **Toolkit** | Find jobs, Resumes and cover letters, Read one application form, Run problems, Checks and Upkeep | `server::the_toolkit_page_shows_a_command_and_starts_the_next` |
| 4 | Under documents, use **Find a company** and the letters | Base documents first, companies A to Z; the list scrolls in its own box | `server::a_long_document_list_scrolls_and_jumps_by_letter` |
| 5 | **Generate PDF**, **Open PDF**, **Edit** and **PNG** on a document | Each does what it says | partly: `server::an_existing_pdf_is_only_replaced_when_asked` |
| 6 | Run each button under Checks and Upkeep (Check, List, Run, Show) | Output appears in the panel, which can be resized; no traceback | partly: `server::the_new_commands_take_checked_values_and_problems_are_listed` |
| 7 | Paste a job link under **Read one application form**, **Read the form** | Same result as `ats fetch` | partly: `server::commands_are_a_fixed_list_with_checked_values` |
| 8 | After a run with errors | **Run problems** lists them, and the tab has an attention dot until seen | partly: `server::the_new_commands_take_checked_values_and_problems_are_listed`, `viewer_applications::a_dot_says_when_your_files_need_you` |
| 9 | Press Ctrl-C in the terminal | The server stops | manual |

## Not covered by the automated tests

- Several browsers or tabs writing at once.

[What it does](../features/toolkit-page.md) · [All testing guides](../new-version-testing.md)
