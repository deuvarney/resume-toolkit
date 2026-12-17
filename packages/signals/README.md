# rtk-signals

Company signals on job cards: employee ratings, recent layoffs, and research
links (Glassdoor, Indeed, Blind, Levels.fyi, layoff news).

**Reads local files only.** Review sites forbid automated access, so ratings are
saved by hand (by you, or by Claude on request from a normal web search) in
`user/reference/company-ratings.csv`. Layoff data comes from CSV exports you
download into `user/reference/layoffs/`. Ratings expire after `stale_after_days`;
`uv run company-signals --unrated` lists what's due for a lookup.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-signals` 0.0.1 · import `rtk_signals` · Python >=3.11
- **Depends on:** `rtk-core`
- **Tests:** `uv run pytest packages/signals`

### Plugins

| Plugin | What it does |
|---|---|
| `scorer.company_signals` | Employee rating and recent layoffs on each match (from your files), plus research links |

#### `scorer.company_signals`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.company_signals]
ratings_file = 'reference/company-ratings.csv'
layoffs_dir = 'reference/layoffs'
stale_after_days = 90
low_rating = 3.5
min_reviews = 25
neutral_rating = 3.5
points_per_star = 4
points_max = 8
layoff_window_days = 365
layoff_penalty = 0
research_links = []
```

### Commands

- `uv run company-signals`: Check the ratings and layoff files the job watcher reads, and list companies due for a rating lookup.

<!-- end generated -->
