# Prepare: application forms and answers

For one job: why it scored as it did, its application form with your saved answers, and your documents.

**Code:** `packages/server/src/rtk_server/forms.py`, `web/server.js`, `packages/apply/`, `packages/ats/`

## Automated

```
uv run pytest packages/server/tests/test_forms.py packages/apply/tests packages/ats/tests packages/outputs/tests/test_demo_answers.py
```

## Manual

### Fit and documents (server, demo)

| # | Do this | Expected result |
|---|---|---|
| 1 | Click **Prepare** on a card | Tabs **Fit**, **Application form** and **Your documents** |
| 2 | Read **Fit** | A score ring matching the card, your stack in the posting, what it names that you lack, and the reasons |
| 3 | **Your documents** → **Copy tailoring request** | The request is on the clipboard and names the job |
| 4 | **Open the document editor** | The editor opens on a document for the company, or the base resume |

### Application form (server)

| # | Do this | Expected result |
|---|---|---|
| 1 | **Application form** → **Find the application form** on a job from a company that uses Greenhouse, Ashby or Lever | A spinner with a log, then "Matched:" with location, posted date and salary compared with the card |
| 2 | Check the question groups: To answer, To check, Ready, Demographics & consent, All | Required and Optional chips; demographic and consent questions have no answer and no editor |
| 3 | Type an answer for an unanswered question and save it | It is in `reference/answers/`, the earlier file is backed up, and reopening shows it as Ready |
| 4 | Copy a ready answer | The clipboard has it |
| 5 | Try to save an answer whose second line starts with `## ` or `Status:` | It is refused with a plain message |
| 6 | Choose a job whose company has no public board | It says no form could be matched, shows the log, and offers the saved posting and a careers search |
| 7 | **Find it again** on a matched form | It is read again; saved listing links are kept |

### Command line

| # | Do this | Expected result |
|---|---|---|
| 1 | `uv run ats fetch <a job link you picked>` | `jobs/applications/<slug>/` holds the posting, the form and the questions mapped to your answers |
| 2 | The same link with `?gh_jid=` on a company's own site, without `--board` | It asks you to add `--board` |
| 3 | A Workday or iCIMS link | It says there is no public form feed |

## Not covered by the automated tests

- The real hiring platforms: the tests use saved responses. Fetch only jobs you chose, one at a time.
- Nothing submits a form; you do that on the company's site.

[What it does](../features/prepare.md) · [All testing guides](../new-version-testing.md)
