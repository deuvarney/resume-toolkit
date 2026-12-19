# rtk-source-kit

Building blocks for job sources, so a source package holds only what's specific
to its site (its field mapping, the terms it follows, its pacing floors). Used by
`boards`, `remotive`, `remoteok`, `himalayas` and the template in
`examples/source-template/`; a source kept outside this repo can use it too.

- `Http`, `Budget`: polite HTTP (honest user agent, request cap, a pause between
  requests, a response cache, a stop on 429/503).
- `description_lines`: posting HTML in the shared description format ("## "
  headings, "• " bullets), so the stack check finds the required section.
- `is_us`, `workplace`, `salary_text`, `parse_iso`, `parse_epoch`, `posted_text`:
  a board's fields in the shared job format.
- `FeedSource`: a base for sources whose listing already has each description:
  pacing floors a config can't lower, the shared filters (`days`, `location`,
  `keywords`) applied to each job, and details() without another request.

Guide: [docs/writing-a-source.md](../../docs/writing-a-source.md).

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-source-kit` 0.0.1 · import `rtk_source_kit` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-ats`, `rtk-eligibility`
- **Tests:** `uv run pytest packages/source-kit`

<!-- end generated -->
