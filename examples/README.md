# Sample inputs

Everything the toolkit expects you to provide, filled in for a fictional user
(Jane Doe: a senior web engineer whose home states are Oregon and New Mexico).
`user/` holds your real versions at the same paths, and git ignores it.

## Start

```
uv run toolkit init        # copies examples/user/* into user/ and CLAUDE.local.md to the root,
                           # skipping anything you already have
```

Then edit each file, and check the pieces that read them:

```
uv run toolkit check                                  # the config and every profile
uv run company-signals                                # ratings + layoff files load
uv run resume-render user/base/Resume_Base.txt        # renders to one page, passes the checker
scripts/jobwatch.sh --dry-run --max-pages 3           # the job watcher, saving nothing
```

## What each file is for

| File | Used by | What to put in it |
|---|---|---|
| `CLAUDE.local.md` | Claude (loaded automatically) | Who you are, your contact block, which employer is your current/previous/oldest role, your file prefix, known issues to flag |
| `user/toolkit.toml` | everything | The whole workflow: job watcher profiles (which sources, checks, scorers, outputs), document settings, and each plugin's settings. Read its comments |
| `user/base/Resume_Base.txt` | tailoring, `resume-render` | Your full one-page resume in the plain-text format in CLAUDE.md "Format". Every tailored resume starts from it |
| `user/base/CoverLetter_Base.txt` | cover letters | Your base letter; blocks separated by blank lines, `* ` bullets |
| `user/reference/applicant-profile.toml` | eligibility check, `applied` chip, application answers | Home states, commute area, relocation, current employer, pay rule, work authorization. Never goes into a resume |
| `user/reference/applications.csv` | "Applied" chip on job cards | One row per application |
| `user/reference/company-ratings.csv` | rating on job cards | Employee ratings you looked up (or asked Claude to). One row per company + source |
| `user/reference/layoffs/*.csv` | layoff note on job cards | Layoff / WARN data you downloaded from a source whose terms allow it. Columns are detected |
| `user/reference/confirmed-skills.md` | tailoring (hard rule 1) | Skills you have that aren't on the base resume, with where you confirmed them |
| `user/reference/cover-letter-template.md` | cover letters | Letter structure, rules, and a bank of story bullets with results |
| `user/reference/work-log.md` | tailoring, answers | What you did at your current job, project by project. The richest source for bullets |
| `user/reference/answers/` | application questions, `ats fetch` | Your answer bank; see its README |

Every fact in these files counts as a source for your resumes (CLAUDE.md hard
rule 1), so only write down what's true.
