# Documents: resumes and cover letters

Rendering a `.txt`, the checker, rules and layouts, the editor beside the printed page, and marking as sent.

**Code:** `packages/documents/`, `packages/format-classic/`, `packages/render-chrome/`, `packages/render-docx/`, `packages/rules-default/`, `packages/server/src/rtk_server/documents.py`, `web/editor.html`

## Automated

```
uv run pytest packages/documents/tests packages/format-classic/tests packages/render-chrome/tests packages/render-docx/tests packages/server/tests/test_server.py packages/outputs/tests/test_demo_preview.py
```

## Manual

### Command line

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run resume-render base/Resume_Base.txt` (path inside the home folder) | .html, .pdf ("1 page"), .png and .md beside it, a length table and "lint: no issues" | `cli::render_writes_and_lints`, `examples::sample_documents_render_one_page` |
| 2 | Open the `.png` and the `.html` | One page; the HTML shows a fits/over badge | partly: `fit::the_fit_readout_agrees_with_the_printed_pdf` |
| 3 | `uv run resume-render base/CoverLetter_Base.txt` | A one-page letter; no Markdown copy | `cli::render_letter_without_html_renderer`, `examples::sample_documents_render_one_page` |
| 4 | Lengthen a bullet past its budget and run `uv run resume-lint` on it | The bullet is named with its length and limit; exit status 1. Undo | `documents::length_budgets`, `cli::lint_main` |
| 5 | Add enough bullets to spill onto a second page and render | Exit status 2 and the page count. Undo | manual |
| 6 | `uv run resume-rules list`, then `show default/classic-one-page` | The rules, then one profile's limits and design | partly: `rules::every_shipped_profile_is_valid_and_says_where_it_came_from` |
| 7 | `uv run resume-render … --renderers html,pdf,docx` | A Word copy too, that opens in a word processor | partly: `docx::resume_docx` |

### Editor (server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Open **Documents**, choose the base resume, change a word in **Text** | The preview follows and **Save** becomes available | `server::the_editor_page_shows_lengths_and_saves`, `server::the_editor_previews_and_saves_without_touching_a_sent_document` |
| 2 | **Rules**, **Layout**, **Design**: change one thing in each | The preview follows each | `server::the_editors_own_controls_change_rules_and_mark_what_changed`, `demo_preview::the_editor_redraws_the_page_as_settings_change` |
| 3 | Click a heading in the preview | It offers the setting that controls it | `preview_click::every_visible_part_of_a_resume_leads_somewhere`, `preview_click::a_choice_opens_its_tab_or_selects_the_line` |
| 4 | **Checks**, **Compare**, **Posting** | Lengths and warnings; differences from another base document; a saved job's skills | `server::the_editor_compares_shows_coverage_and_locks` |
| 5 | **Save as a copy…**, then leave the page with unsaved changes | A new file; leaving asks first | partly: `editor_controls::unsaved_settings_are_not_dropped_without_asking` |
| 6 | **Generate PDF**, then **Open the PDF** and **Make a Word copy** | A one-page PDF and a Word file (demo: says what is simulated) | `server::the_word_copy_is_made_by_the_docx_renderer`, `server::an_existing_pdf_is_only_replaced_when_asked` |
| 7 | **Mark as sent**, try to edit, then **Unmark as sent** | It is locked and says why; unmarking asks first | `server::a_document_marked_as_sent_is_locked` |

![The document editor](editor.png)

## Not covered by the automated tests

- How the page looks with Proxima Nova and without it: compare line breaks by eye.

[What it does](../features/documents.md) · [All testing guides](../new-version-testing.md)
