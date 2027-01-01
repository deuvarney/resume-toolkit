# rtk-checks

Job checks that decide which jobs are candidates and which are rejected:

- `title` keeps titles with an area word and a role word, and drops excluded ones.
- `us_location` sends jobs outside the US to their own section (listed, not checked).
- `stack` reads the posting's *required* section: a stack you lack rejects the
  job, unless it's marked optional or offered alongside one of your languages, in
  which case it only warns. It also flags mentions and marks "less preferred" stacks.

All patterns are settings in `user/toolkit.toml`; this package holds only the logic.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-checks` 0.0.3 · import `rtk_checks` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/checks`

### Plugins

| Plugin | What it does |
|---|---|
| `check.title` | Keeps jobs whose title has an area word and a role word and no excluded word |
| `check.us_location` | Sends jobs outside the US to their own section (listed, not checked) |
| `check.stack` | Rejects jobs whose required section needs a stack you lack; warns, flags, marks less preferred |
| `check.labor_cert` | Labels postings that read like a green-card labor-certification (PERM) ad |

#### `check.title`

No defaults: set `[plugins.title]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `check.us_location`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.us_location]
us_patterns = ['\b(USA|US|United States)\b', '\bU\.S\.(A\.?)?', '(?i)\d+ Locations']
require = 'any'
```

#### `check.stack`

No defaults: set `[plugins.stack]` in `user/toolkit.toml` (every key is explained in `examples/user/toolkit.toml`).

#### `check.labor_cert`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.labor_cert]
signals = [['company and work site in the first line', 2, '\((?:[^()\n]*?\b(?:Inc|LLC|L\.L\.C|Corp|Corporation|Ltd|LLP)\b\.?)[^()\n]*;\s*[^()\n]+\)'], ["experience 'in the job offered' or 'related occupation'", 2, '(?i)\bin the (?:position|job|occupation) offered\b|\bor (?:a |any )?related (?:occupation|role)\b'], ["'in the alternative, the employer will accept'", 2, '(?i)\bin the alternative\b[^.\n]{0,80}\baccept'], ["'... permitted pursuant to company policy'", 2, '(?i)\bpermitted pursuant to company policy\b'], ['names the labor certification', 3, '(?i)\bPERM\b|\blabor certification\b|\bnotice of filing\b|\bETA[- ]?9089\b'], ["'multiple positions'", 1.5, '(?i)\bmultiple (?:positions|openings)\b'], ['#LI-DNI (kept off LinkedIn)', 1, '#LI-DNI\b'], ["degree 'or foreign equivalent'", 1, '(?i)\bforeign (?:educational )?equivalent\b'], ["'any interested applicant may ...'", 1, '(?i)\bany interested applicant\b'], ["years spelled out, 'five (5) years'", 0.5, '(?i)\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s*\(\d+\)\s*(?:years?|months?)\b'], ['salary quoted to the cent', 0.5, '\$\s?\d{1,3}(?:,\d{3})+\.\d{2}\b']]
possible_at = 3.5
likely_at = 5
```

<!-- end generated -->
