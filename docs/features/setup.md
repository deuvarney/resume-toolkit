# Setup, settings and privacy

Everything about you lives in one home folder (`user/`, or wherever `RESUME_TOOLKIT_HOME` points) that git never
tracks. The code holds nothing personal, so you can pull updates without losing anything.

## Getting started

```
uv sync                  # install every package
uv run toolkit init      # copy a fictional user's files into your home folder; never overwrites
uv run toolkit check     # validate toolkit.toml and list each profile
```

Then replace the fictional details. `examples/README.md` explains each file.

## What is in the home folder

| File or folder | What it holds |
|---|---|
| `toolkit.toml` | Settings for every plugin, and your profiles |
| `base/` | Your base resume and cover letter |
| `tailored/<Company>/` | Documents made for one company |
| `reference/` | Application log, facts for forms, saved answers, ratings, layoff files |
| `jobs/` | Results pages, saved postings, run logs |

## Other commands

- `uv run toolkit plugins` lists what is installed, with each job source's terms of use.
- `uv run toolkit version` prints the versions. `uv run toolkit migrate` upgrades an older settings file.

## Privacy

The privacy guard (`make privacy`, and the commit hook from `make hooks`) reads your name, contact details,
employers and file prefix from your private files and fails if any appears in a file git would track.

---
[How to test it](../testing/setup.md) · [All features](../using-the-pages.md)
