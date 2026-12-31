# Server and Toolkit page

`uv run toolkit-server` (or `make serve`) serves the pages from your own machine with your files connected, and
runs commands from buttons. It is optional: everything also works from disk and the command line.

The **Toolkit** page has:

- **Find jobs:** start a run, redraw a day.
- **Resumes and cover letters:** base documents first, then companies A to Z; generate, open and edit.
- **Read one application form:** paste a job link.
- **Run problems**, **Checks** and **Upkeep:** errors from runs, config checks, tidying the log, plugins, versions.

It listens on this machine only, and the address it prints holds a key made at each start. Treat that address
like a password. [What it may read and write](../../packages/server/README.md).

---
[How to test it](../testing/toolkit-page.md) · [All features](../using-the-pages.md)
