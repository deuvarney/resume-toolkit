# Application answer bank

SAMPLE for a fictional user. Answers to the free-text and factual questions that
come up on application forms. It grows with use: every answer you pick or edit on
a real application goes back in here, marked with the company and date, so later
drafts start from your own words. `uv run ats fetch` maps each question on a
form to the file below that covers it.

## Files

| File | Question types it covers |
|---|---|
| `facts.md` | Yes/no and short factual fields: work authorization, sponsorship, links, location, pay |
| `why-company.md` | Why this company / why this role / what interests you about us |
| `technical-challenge.md` | Hardest technical problem, a bug you're proud of finding |
| `proudest-work.md` | Project you're proudest of, biggest impact |
| `ai-development.md` | How you use AI coding tools, LLM experience |
| `leadership.md` | Leading without authority, mentoring |
| `collaboration.md` | Working with product/design, handling disagreement |
| `remote-work.md` | Remote and distributed teams, async communication |
| `open-questions.md` | Question types you still need to answer once |

Only `facts.md`, `why-company.md` and `open-questions.md` have samples here;
start the others the same way when a form first asks.

## Entry format

```
## <short label>
Status: draft | approved | used
Used: <Company> (<YYYY-MM-DD>), ...        <- only once used on a real application
Seen as: "<the exact question wording>"     <- add each new wording that maps here
Length: ~N words

<answer text>
```

- **draft**: written by Claude from your files, not yet read by you.
- **approved**: you read it and it sounds like you.
- **used**: submitted on at least one application (add to `Used:`).
- Company-specific lines are in `<angle brackets>` and must be filled in or cut.

## Never answered automatically

- EEO / demographic / veteran / disability questions: you answer these.
- Pay, start date, relocation, travel, clearance, on-call: Claude asks each time
  unless `open-questions.md` or `facts.md` has an approved standing answer.
- Legal attestations and AI-policy declarations: your statements to make.
- Submitting the form: you review and submit.
