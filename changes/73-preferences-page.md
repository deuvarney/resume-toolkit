- **Preferences page** (#73, part of #18): `jobs/preferences.html`, linked from the
  results page toolbar. Edit your skills (with suggestions from saved cards), what you
  don't want (dealbreakers, less-preferred stacks, title words), scoring and source
  limits, per profile, with where each value comes from; changes go to every profile
  (`[plugins.*]`) or one (`[profiles.<name>.plugins.*]`). New profiles extend another,
  optionally from a frontend-leaning template (also in the sample config as
  `[profiles.frontend]`). With `toolkit.toml` connected (File System Access API, no
  server) it saves in place: only the changed values, comments and layout kept, read
  back and checked first, a dated backup and a changelog line, undo; what it can't
  change safely falls back to a TOML snippet. Also a `scripts/jobwatch.sh` command
  builder and a stack-points preview on the latest day.
- **Settings schema**: plugins may declare `settings_schema` (type, range, choices,
  label, help, advanced; `rtk_core.schema`), inferred from `defaults` otherwise.
  `toolkit check` now reports declared settings with the wrong type or range. The
  viewer writes `data/settings.js` and `data/skills.json` for the page. The file-access
  code both pages use moved to `shared.js` next to `index.html`.
