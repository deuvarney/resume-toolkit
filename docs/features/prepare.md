# Prepare: fit, application form and your documents

**Prepare** on a job card gathers what you need to apply. You submit the application yourself.

| Tab | What it shows |
|---|---|
| **Fit** | The score, your stack in the posting, what it names that you lack, and the reasons |
| **Application form** | The company's questions, with your saved answers |
| **Your documents** | A tailoring request to copy, and your resume and letter for the company |

## The application form (server)

**Find the application form** asks the company's public Greenhouse, Ashby or Lever board about this one job, and
shows how the posting it found compares with the card (title, location, date, pay). Questions are grouped into To
answer, To check, Ready, Demographics & consent and All. You can add or edit an answer; it is saved to
`reference/answers/` with a backup. Demographic and consent questions are never filled or saved.

From disk, the page gives you the command instead:

```
uv run ats fetch <link to the job>
```

The result is in `jobs/applications/<slug>/`. `uv run ats harvest` and `catalog` collect common questions.

## Limits

Other hiring systems (Workday, iCIMS and the like) publish no form feed (#191). Listings from an aggregator are
not always matched to the company's board (#204).

---
[How to test it](../testing/prepare.md) · [All features](../using-the-pages.md)
