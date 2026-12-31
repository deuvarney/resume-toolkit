# Documents: resumes and cover letters

Rendering a `.txt`, the checker, rules and layouts, the editor beside the printed page, and marking as sent.

**Code:** `packages/documents/`, `packages/format-classic/`, `packages/render-chrome/`, `packages/render-docx/`, `packages/rules-default/`, `packages/server/src/rtk_server/documents.py`, `web/editor.html`

## Automated

```
uv run pytest packages/documents/tests packages/format-classic/tests packages/render-chrome/tests packages/render-docx/tests packages/server/tests/test_server.py packages/outputs/tests/test_demo_preview.py
```

## Manual

### Command line

| # | Do this | Expected result |
|---|---|---|
| 1 | `uv run resume-render base/Resume_Base.txt` (path inside the home folder) | .html, .pdf ("1 page"), .png and .md beside it, a length table and "lint: no issues" |
| 2 | Open the `.png` and the `.html` | One page; the HTML shows a fits/over badge |
| 3 | `uv run resume-render base/CoverLetter_Base.txt` | A one-page letter; no Markdown copy |
| 4 | Lengthen a bullet past its budget and run `uv run resume-lint` on it | The bullet is named with its length and limit; exit status 1. Undo |
| 5 | Add enough bullets to spill onto a second page and render | Exit status 2 and the page count. Undo |
| 6 | `uv run resume-rules list`, then `show default/classic-one-page` | The rules, then one profile's limits and design |
| 7 | `uv run resume-render … --renderers html,pdf,docx` | A Word copy too, that opens in a word processor |

### Editor (server, demo)

| # | Do this | Expected result |
|---|---|---|
| 1 | Open **Documents**, choose the base resume, change a word in **Text** | The preview follows and **Save** becomes available |
| 2 | **Rules**, **Layout**, **Design**: change one thing in each | The preview follows each |
| 3 | Click a heading in the preview | It offers the setting that controls it |
| 4 | **Checks**, **Compare**, **Posting** | Lengths and warnings; differences from another base document; a saved job's skills |
| 5 | **Save as a copy…**, then leave the page with unsaved changes | A new file; leaving asks first |
| 6 | **Generate PDF**, then **Open the PDF** and **Make a Word copy** | A one-page PDF and a Word file (demo: says what is simulated) |
| 7 | **Mark as sent**, try to edit, then **Unmark as sent** | It is locked and says why; unmarking asks first |

![The document editor](editor.png)

## Not covered by the automated tests

- How the page looks with Proxima Nova and without it: compare line breaks by eye.

[What it does](../features/documents.md) · [All testing guides](../new-version-testing.md)
