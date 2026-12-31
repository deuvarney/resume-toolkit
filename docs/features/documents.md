# Resumes and cover letters

A document is a plain `.txt` file. The toolkit turns it into a page, checks it, and keeps it to the length you set.

## Command line

```
uv run resume-render base/Resume_Base.txt   # .html .pdf .png .md, then the checker (path as on your disk)
uv run resume-lint <file.txt>               # the checker only
uv run resume-rules list                    # rules to follow; `show <id>`, `use <document> <id>`
```

`resume-render` exits 2 when the result is not one page (or what the rules say) and 1 on checker errors. Add
`--renderers html,pdf,docx` for a Word copy. A file with "Cover" in its name is treated as a letter.

## Editor (server)

**Documents** puts the text beside the printed page. Its tabs: **Text**, **Rules** (length, counts, wording),
**Layout**, **Design** (colour, font, sizes), **Checks**, **Compare** (against another base) and **Posting** (which
skills a saved job names that the document does or doesn't). **Mark as sent** locks a document so what you sent
stays as it was.

## Settings

`[documents]` in `toolkit.toml` picks the formats, outputs (`renderers`), checks (`linters`) and your file
prefix. A document's chosen rules replace your default limits.

## Limits

PDF and PNG need Chrome; the PNG preview needs macOS. Fonts fall back from Proxima Nova to Avenir Next.

---
[How to test it](../testing/documents.md) · [All features](../using-the-pages.md)
