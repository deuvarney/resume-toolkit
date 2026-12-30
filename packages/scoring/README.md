# rtk-scoring

The parts of the 0–100 fit score behind the "Recommended" sort. Each scorer
adds or subtracts points and gives a reason (hover a card's score to see them);
the engine adds them in the profile's order and clamps the total.

`backend_focus` takes a few points off a job that is mainly or only backend
engineering: a backend title with (almost) no frontend in the posting loses
the most; a neutral title on an all-backend posting loses a little; a title or
posting that is clearly mixed loses nothing.

`applied` also puts the "Applied" chip on a card, from your application log and
any folders of past applications. Your current employer gets a "Current
employer" chip instead, read from your applicant profile.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-scoring` 0.0.2 · import `rtk_scoring` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/scoring`

### Plugins

| Plugin | What it does |
|---|---|
| `scorer.salary` | Points for the top of the salary range (neutral when not listed) |
| `scorer.skills` | Points per listed top skill that's one of your skills (from the posting when a job has no skill tags) |
| `scorer.level` | Points for the title's level (first matching pattern wins) |
| `scorer.title_bonus` | Extra points for title patterns (all matches add up) |
| `scorer.industry` | Extra points when the listing's industry tags match a pattern (or, with no tags, its company intro) |
| `scorer.remote` | Points for fully remote (fewer for remote-or-hybrid) |
| `scorer.freshness` | Points for jobs posted in the last few hours |
| `scorer.warnings` | Points off per warning and per top skill that's a stack you lack |
| `scorer.applied` | "Applied" chip from your application log and folders, and points off for a past application |
| `scorer.required_section` | Points off when the posting has no clear required section |
| `scorer.backend_focus` | A few points off when the job is mainly or only backend engineering |
| `scorer.role_focus` | Points for or against the kinds of role you name, in any field |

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
from_description = true
common_skills = []
common_points_each = 0
few_tools_threshold = 4
few_tools_points = 0
known_tools = [
  'React', 'Angular', 'Vue', 'Svelte', 'Next.js', 'Nuxt', 'Redux', 'TypeScript',
  'JavaScript', 'Node.js', 'Python', 'Django', 'Flask', 'FastAPI', 'Java', 'Spring Boot',
  'Kotlin', 'Scala', 'Golang', 'Rust', 'Ruby', 'Rails', 'PHP', 'Laravel', 'C#', '.NET',
  'C++', 'Swift', 'Elixir', 'Clojure', 'GraphQL', 'PostgreSQL', 'Postgres', 'MySQL',
  'MongoDB', 'DynamoDB', 'Redis', 'Cassandra', 'Elasticsearch', 'Snowflake', 'BigQuery',
  'Kafka', 'Spark', 'Airflow', 'AWS', 'Azure', 'GCP', 'Google Cloud', 'Kubernetes',
  'Terraform', 'Lambda', 'React Native', 'Flutter', 'Tailwind'
]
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
from_description = false
intro_lines = 8
role_heading = "(?i)^\\W*(about (the|this) (role|position|job|opportunity)|the (role|position|opportunity)|(what|who) you('ll| will)|your (role|impact|responsibilities)|responsibilities|in this role|the team|job (summary|description)|role (summary|overview)|position (summary|overview)|requirements|qualifications)\\b"
skip_lines = '(?i)benefit|insurance (plan|coverage|options)|medical, dental|dental|401\(?k|\bpto\b|paid (time|leave|parental)|stipend|wellness|well-being|equal (employment )?opportunit|\beeo\b|disabilit|veteran|accommodat|e-verify|background check|salary|compensation|pay range|\$\d|privacy|recruit(ing|ment) (fraud|scam)|security clearance|\bfraud\b|\bscam|never ask|work-life|contractor|job type'
ignore_words = '(?i)^(healthy|healthier|healthiest|healthily|financially)$'
weak_words = '(?i)^(security|payments?|insurance)$'
company_cue = "(?i)\\b(we are|we're|is an?|is the|are an?|leader|leading|compan(y|ies)|platform|solutions|provider|mission|helping|serv(e|es|ing)|industry|institutions|carriers?|firm)\\b"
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
applied_before_months = 0
```

#### `scorer.required_section`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.required_section]
penalty_no_required_section = 3
```

#### `scorer.backend_focus`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.backend_focus]
backend_title = '(?i)\b(back[- ]?end|server[- ]side)\b'
broad_title = '(?i)\b(full[- ]?stack|front[- ]?end|ui|ux|web|mobile|product engineer)\b'
backend_role_statement = '(?i)\b(?:hiring|looking for|seeking|as)\s+(?:an?\s+)?(?:(?:senior|staff|principal|lead|sr\.?)\s+)*(?:back[- ]?end|server[- ]side)\s+(?:software\s+)?engineers?\b|\ban?\s+back[- ]?end engineer who\b'
backend_terms = '(?i)\b(back[- ]?end|server[- ]side)\b'
frontend_terms = '(?i)\b(front[- ]?end|full[- ]?stack|react|vue|angular|svelte|next\.?js|css|html|ui|user interfaces?|web app(lication)?s?|design systems?)\b'
backend_lean_title = '(?i)\((?:back[- ]?end|server[- ]side)\b[^)]*\)|\bback[- ]?end[- ](?:focused|heavy|leaning|oriented)\b'
backend_lean_posting = '(?i)\bback[- ]?end[- ](?:focused|heavy|leaning|oriented)\s+(?:full[- ]?stack\s+)?(?:role|position|engineer|developer|individual contributor)\b|\b\d{2}/\d{2},?\s+back[- ]?end\b'
min_frontend_mentions = 2
mixed_frontend_mentions = 6
min_backend_mentions = 3
backend_only_penalty = 6
mainly_backend_penalty = 3
```

#### `scorer.role_focus`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.role_focus]
focuses = []
min_mentions = 3
```

### Commands

- `uv run applications`: Check the application log for duplicates, odd dates and spellings; tidy it with --write.

<!-- end generated -->
