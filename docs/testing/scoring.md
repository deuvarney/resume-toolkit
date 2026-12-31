# Scoring, filtering and company signals

Why a job is kept, rejected or ranked: the fit score, deal breakers, role focus, location rules, and the ratings and layoffs read from your own files.

**Code:** `packages/scoring/`, `packages/signals/`, `packages/eligibility/`, `packages/checks/`

## Automated

```
uv run pytest packages/scoring/tests packages/signals/tests packages/eligibility/tests packages/checks/tests packages/outputs/tests/test_fit.py tests/test_baseline.py
```

`tests/test_baseline.py` re-scores your own saved days; it is skipped without them. A difference you meant is accepted with `--update-baselines`.

## Manual

### Score and rules

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | On a results page, open **why this score** on a card | One line per part, and the parts add up to the score | partly: `scoring::skills` |
| 2 | Add a skill a posting names (and you lack in `my_skills`), then `uv run jobwatch --rebuild --no-open` | The card's score and reasons include it | partly: `scoring::skills`, `engine::cli_startup_line_and_rebuild` |
| 3 | In `toolkit.toml`, under `[plugins.role_focus]` set `focuses = [{ name = "platform", words = ["platform"], points = 7 }]`, then `uv run jobwatch --rebuild --no-open` | A matching job shows "+7 platform focus" in its reasons | partly: `role_focus::a_job_is_scored_by_the_focus_it_shows`, `role_focus::the_reason_says_which_way_and_why` |
| 4 | Change it to `points = 80` and rebuild | It stops with a message that points run from -50 to 50. Set `focuses = []` again | `role_focus::a_broken_entry_is_named` |
| 5 | Look at the rejected section | Each rejected job says which required stack or rule rejected it | `checks::required_dealbreaker_blocks` |

### Location rules and company signals

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run eligibility jobs/postings/*.md` from the home folder | A verdict for each posting that restricts location, then a count | `cli::reports_verdicts` |
| 2 | `uv run company-signals --check` | The number of rating rows and layoff rows loaded, with the columns used | `cli::check_and_company` |
| 3 | `uv run company-signals --unrated` | The day's companies with no recent rating | `cli::unrated` |
| 4 | Add a rating row for a listed company, then `--rebuild` | Its card shows the rating | partly: `signals::newest_row_per_source_wins` |
| 5 | Put a layoff CSV in `reference/layoffs/`, then `--rebuild` | Matching cards show the layoff with its source | partly: `signals::layoffs_auto_detect_and_window` |

## Not covered by the automated tests

- Whether a score is *useful*: skim the top and bottom of a real day.

[What it does](../features/scoring.md) · [All testing guides](../new-version-testing.md)
