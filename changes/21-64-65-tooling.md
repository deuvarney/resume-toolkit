- **Changelog fragments** (#21): each change adds `changes/<issue-or-slug>.md`
  instead of editing `CHANGELOG.md`; `uv run toolkit changelog` shows them,
  `--collect` moves them in at release time, `--check BASE` (run in CI on pull
  requests) fails a branch that changes `packages/` without one.
- **Privacy guard in worktrees** (#64): it reads the private files from the main
  checkout when run in a `git worktree`, instead of skipping.
- **Results-page tests in CI** (#65): the workflow installs Chrome and sets
  `REQUIRE_CHROME=1`, so those tests fail there instead of skipping.
