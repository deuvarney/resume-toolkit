# rtk-eligibility

Job check: can you be hired from one of your home states? It reads where a
posting can hire (state allow/deny lists, commute radii, required office days,
"must be based in") against the home states and commute area in your applicant
profile (`user/reference/applicant-profile.toml`, private).

An excluded posting is rejected with a "Location" blocker. A partial list or a
soft "based in" only warns. Without the profile the check is skipped, never guessed.
`uv run eligibility` reports on saved postings.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-eligibility` 0.0.1 · import `rtk_eligibility` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/eligibility`

### Plugins

| Plugin | What it does |
|---|---|
| `check.eligibility` | Rejects jobs that can't hire in any of your home states; warns on partial lists and office rules |

#### `check.eligibility`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.eligibility]
profile = 'reference/applicant-profile.toml'
reject_excluded = true
enabled = true
```

### Commands

- `uv run eligibility`: Report the location verdict for saved postings, using your applicant profile.

<!-- end generated -->
