# Private project instructions (git-ignored)

SAMPLE for a fictional user. Copy to the project root as CLAUDE.local.md and
replace everything. Claude Code loads it alongside CLAUDE.md, which refers to it
for anything personal. Keep anything that identifies you here, never in a
tracked file.

## Who the user is

CLAUDE.md says "the user"; that's Jane Doe, below.

- Jane Doe, goes by Jane. Remote.
- Senior Software Engineer at Acme Analytics (data tools for retailers), Mar 2022 – present.
- Previously Software Engineer at Globex Software (Jun 2018 – Feb 2022), Junior Developer at Initech (Jul 2016 – May 2018).
- BS Computer Science, Example State University.
- 9+ years experience. Core: React, TypeScript, Node.js, Python, AWS, PostgreSQL.

Contact block used on every document:

```
(555) 010-0199 | jane.doe@example.com | https://www.linkedin.com/in/example
```

## Files and standard lines

- **File prefix `<P>` = empty:** `user/base/Resume_Base.txt`, `user/tailored/<Company>/Resume_<Company>.txt`,
  `CoverLetter_<Company>.txt`. (Match `[documents] file_prefix` and `[plugins.applied] file_prefix` in `user/toolkit.toml`.)
- **Standard AI skills line** (tailoring step 6), if you have one:
  `AI & Agentic Development: Copilot | LLM Integration | OpenAI`

## Roles in the resume (CLAUDE.md hard rule 2)

| CLAUDE.md says | Role | Bullets | Limit each |
|---|---|---|---|
| current role | Acme Analytics | 5 | ≤ 220 chars |
| previous role | Globex Software | 4 | ≤ 200 chars |
| oldest role | Initech | 2 | ≤ 170 chars (≤ 115 for one line) |

**Fitting the page:** the Initech bullet is the first lever: cut it to one line
before trimming anything newer.

## Known issues to flag, not fix silently

- (List anything a reader might ask about: a gap, a title that changed, a
  company that was acquired and renamed. Claude flags these instead of hiding them.)
