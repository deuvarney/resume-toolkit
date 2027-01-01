# Scoring, filtering and company signals

Every job is first checked, then scored from 0 to 100. **Why this score** on a card lists each part.

## Checks (reject or label)

| Check | What it does | Setting |
|---|---|---|
| Title | Needs an area word and a role word, and no excluded word | `[plugins.title]` |
| US location | Lists jobs outside the US separately | `[plugins.us_location]` |
| Stack | Rejects a required stack you lack; marks less preferred ones | `[plugins.stack]` |
| Eligibility | Rejects jobs that can't hire in your home states | `reference/applicant-profile.toml` |
| Labor certification | Labels ads that read like a green-card filing | `[plugins.labor_cert]` |

## Score

Points come from pay, the skills you have, level, title and industry bonuses, remote work and freshness, less
points for warnings, a past application and a missing requirements section. Each has its own section in
`toolkit.toml`, and most are on the [Profiles page](profiles.md). One tool written two ways ("Node" and "Node.js",
"Postgres" and "PostgreSQL") counts once.

## Role focus

Favour or avoid any kind of role, in any field, by the words that signal it:

```toml
[plugins.role_focus]
focuses = [{ name = "platform", words = ["platform", "infrastructure"], points = 7 }]
```

`points` run from -50 to 50. A word in the title is enough; otherwise the posting needs `min_mentions` mentions.
An optional `offset` list names words that show the role is wider than that. There is no page editor for it yet
(#107).

## Ratings and layoffs

Cards show ratings and layoff notices read from your own files: `reference/company-ratings.csv`
(`company,source,rating,reviews,checked,url,notes`) and any CSV in `reference/layoffs/`. Nothing is scraped from
review sites.

```
uv run company-signals --check     # what loads from your files
uv run company-signals --unrated   # today's companies with no recent rating
uv run eligibility jobs/postings/<file>.md   # the location verdict for a saved posting
```

---
[How to test it](../testing/scoring.md) · [All features](../using-the-pages.md)
