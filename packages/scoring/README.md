# rtk-scoring

The parts of the 0–100 fit score behind the "Recommended" sort. Each scorer
adds or subtracts points and gives a reason (hover a card's score to see them);
the engine adds them in the profile's order and clamps the total.

`applied` also puts the "Applied" chip on a card, from your application log and
any folders of past applications. Your current employer gets a "Current
employer" chip instead, read from your applicant profile. A row's optional `url`
column (the posting's link) marks that exact posting as applied to.

`uv run applications` checks the application log: extra spaces, dates in other
formats, one spelling per status, exact and likely duplicate rows, and cells that
look garbled. It writes nothing unless you pass `--write` (which saves a backup
first); likely duplicates are merged only with `--write --merge`, and garbled
cells are only reported.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-scoring` 0.0.1 · import `rtk_scoring` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/scoring`

### Plugins

| Plugin | What it does |
|---|---|
| `scorer.salary` | Points for the top of the salary range (neutral when not listed) |
| `scorer.skills` | Points per listed top skill that's one of your skills |
| `scorer.level` | Points for the title's level (first matching pattern wins) |
| `scorer.title_bonus` | Extra points for title patterns (all matches add up) |
| `scorer.industry` | Extra points when the listing's industry tags match a pattern |
| `scorer.remote` | Points for fully remote (fewer for remote-or-hybrid) |
| `scorer.freshness` | Points for jobs posted in the last few hours |
| `scorer.warnings` | Points off per warning and per top skill that's a stack you lack |
| `scorer.applied` | "Applied" chip from your application log and folders, and points off for a past application |
| `scorer.required_section` | Points off when the posting has no clear required section |

#### `scorer.salary`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.salary]
salary_points = 30
salary_cap = 300000
no_salary_points = 12
```

#### `scorer.skills`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.skills]
my_skills = []
skill_points_each = 6
skill_points_max = 30
```

#### `scorer.level`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.level]
level_points = [['(?i)\b(staff|principal|distinguished)\b', 15], ['(?i)\b(lead|senior|sr\.?)\b', 10], ['.*', 3]]
```

#### `scorer.title_bonus`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.title_bonus]
patterns = []
```

#### `scorer.industry`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.industry]
pattern = '(?!x)x'
points = 5
```

#### `scorer.remote`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.remote]
fully_remote_points = 10
other_remote_points = 4
```

#### `scorer.freshness`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.freshness]
fresh_hours = 6
fresh_points = 5
```

#### `scorer.warnings`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.warnings]
penalty_per_warning = 4
penalty_per_lacking_skill = 4
```

#### `scorer.applied`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.applied]
table = 'reference/applications.csv'
dirs = []
file_prefix = ''
ignore = []
profile = 'reference/applicant-profile.toml'
min_name_length = 5
stale_pending_days = 30
stale_pending_statuses = ['Pending']
stale_pending_label = 'Not followed up'
stale_interview_days = 28
stale_interview_label = 'Interviews ended'
applied_before_penalty = 10
```

#### `scorer.required_section`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.required_section]
penalty_no_required_section = 3
```

### Commands

- `uv run applications`: Check the application log for duplicates, odd dates and spellings; tidy it with --write.

<!-- end generated -->
