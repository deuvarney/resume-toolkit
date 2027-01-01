# rtk-server

The toolkit works two ways. **Pages only** (the default): `scripts/jobwatch.sh` writes static pages you open
from disk. **With the server**: `uv run toolkit-server` serves the same pages from your own machine and adds what
a page on disk can't do.

| | Pages only | With the server |
|---|---|---|
| Results, filters, notes, Applications | yes | yes |
| Writing your CSVs, page data and `toolkit.toml` | Chrome or Edge, after connecting your folder | any browser, already connected |
| Running the watcher, redrawing a day | command line | Toolkit tab (or command line) |
| Checking and rendering documents, reading an application form, config checks | command line | Toolkit tab (or command line) |
| Editing a resume or letter with a live preview, lengths and checks | any editor, then command line | Documents tab |
| Prepare on a job card | copies the commands | reads that job's form, links the posting and editor |
| Running the watcher from the results page, config check after saving Profiles | no | yes |
| Run problems, tidying the log, growing the question catalog, first-time setup | command line | Toolkit tab |

```
uv run toolkit-server            # prints the address and opens it
uv run toolkit-server --port 9000 --no-open
```

Both ways use the same files in your home folder, so you can switch between them. A browser keeps marks and notes
separately for `file://` pages and for the server's address; they meet through `jobs/marks.json`, so connect your
folder once on the file page if you want to carry over what you marked there.

## Your files

The server uses the files in your home folder with nothing to connect. To use a different home folder, set
`RESUME_TOOLKIT_HOME`. To keep one file somewhere else, set it in `toolkit.toml` (a path relative to the home
folder, or an absolute one); the pages, the server and the command line all follow it:

```toml
[plugins.applied]
table = "~/Documents/job-search/applications.csv"

[plugins.company_signals]
ratings_file = "~/Documents/job-search/company-ratings.csv"
layoffs_dir = "~/Documents/job-search/layoffs"
```

## Safety

- It listens on `127.0.0.1` only. There is no option to open it to the network.
- The address it prints carries a key made at each start. Without it every request is refused, so other people
  using the same machine, and web pages you visit, can't read your data or run anything.
- Treat that address like a password. Whoever has it can change your settings, and the settings can name
  plugin folders that a run loads.
- Writes are limited to the files the pages already write (application log, ratings, layoff notices,
  `toolkit.toml`, page data, and their dated backups). Commands are a fixed list; nothing is passed to a shell.
- One command runs at a time, and only when you press its button: nothing is scheduled or repeated. A watcher run
  keeps every source's pacing and caps. A site's terms still apply to you.
- Rendering never replaces an existing PDF without asking, so a document you already sent stays as it was.
  The editor also asks before changing the text of a document that has a PDF, offers to save a copy, and keeps a
  dated backup before the first change each day.
  **Compare** shows what a document changed against its base, **Posting** which skills a saved posting names that
  the document does or does not mention, **Mark as sent** locks a document (recorded in `reference/sent.json`;
  `resume-render` refuses to overwrite it too) and **Make a Word copy** writes the `.docx`.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-server` 0.0.3 · import `rtk_server` · Python >=3.11
- **Depends on:** `rtk-apply`, `rtk-core`, `rtk-documents`, `rtk-outputs`
- **Tests:** `uv run pytest packages/server`

### Commands

- `uv run toolkit-server`: Serve the pages with your files connected, and run the toolkit's commands from them (this machine only).

<!-- end generated -->
