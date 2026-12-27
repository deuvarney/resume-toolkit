# Changelog fragments

Each change adds its own file here instead of editing `CHANGELOG.md`, so open
pull requests never conflict over the same lines.

- Name it after the issue or a short slug: `changes/47-posted-found-dates.md`.
  Files are collected in name order.
- Write the entry exactly as it should appear under `## Unreleased`: one or
  more `- **Thing** (#issue): what changed and why it matters` bullets.
- `uv run toolkit changelog` shows what's pending; at release time
  `uv run toolkit changelog --collect` moves the entries into `CHANGELOG.md`
  and deletes the files.
- CI fails a pull request that changes `packages/` without adding a fragment.
  For a chore with nothing to report, put `[skip changelog]` in a commit message.
