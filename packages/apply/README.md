# rtk-apply

The application helper (`uv run ats`). Given a job you picked on a company's
hiring platform, it saves the posting and application form, runs the location
check on the company's own text, and maps every question to your answer bank
(`user/reference/answers/`). It only reads the hiring platforms' public feeds.

- `fetch <url>`: one job **you** picked. Never run it in bulk.
- `harvest`: one-off reads of a few forms per company, to grow the question catalog.
- `catalog`: rebuild `question-catalog.md` from saved forms, with no requests.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-apply` 0.0.1 · import `rtk_apply` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-ats`, `rtk-eligibility`, `rtk-checks`
- **Tests:** `uv run pytest packages/apply`

### Commands

- `uv run ats`: Read a job's posting and application form from its hiring platform and map the questions to your answer bank.

<!-- end generated -->
