# Prepare: application forms and answers

For one job: why it scored as it did, its application form with your saved answers, and your documents.

**Code:** `packages/server/src/rtk_server/forms.py`, `web/server.js`, `packages/apply/`, `packages/ats/`

## Automated

```
uv run pytest packages/server/tests/test_forms.py packages/apply/tests packages/ats/tests packages/outputs/tests/test_demo_answers.py
```

## Manual

### Fit and documents (server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Click **Prepare** on a card | Tabs **Fit**, **Application form** and **Your documents** | `server::prepare_and_run_open_on_the_results_page` |
| 2 | Read **Fit** | A score ring matching the card, your stack in the posting, what it names that you lack, and the reasons | `server::the_cards_own_prepare_button_passes_its_score_and_skills` |
| 3 | **Your documents** → **Copy tailoring request** | The request is on the clipboard and names the job | partly: `viewer_cardtools::prepare_application_copies_fetch_command_path_and_request` |
| 4 | **Open the document editor** | The editor opens on a document for the company, or the base resume | manual |

### Application form (server)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | **Application form** → **Find the application form** on a job from a company that uses Greenhouse, Ashby or Lever | A spinner with a log, then "Matched:" with location, posted date and salary compared with the card | partly: `server::prepare_shows_a_form_already_read` |
| 2 | Check the question groups: To answer, To check, Ready, Demographics & consent, All | Required and Optional chips; demographic and consent questions have no answer and no editor | `forms::answers_go_only_where_they_fit`, `server::prepare_shows_a_form_already_read` |
| 3 | Type an answer for an unanswered question and save it | It is in `reference/answers/`, the earlier file is backed up, and reopening shows it as Ready | `forms::your_answer_is_saved_for_that_wording_and_your_own_questions_are_not` |
| 4 | Copy a ready answer | The clipboard has it | manual |
| 5 | Try to save an answer whose second line starts with `## ` or `Status:` | It is refused with a plain message | `forms::an_answer_cannot_add_lines_to_the_bank_with_a_carriage_return` |
| 6 | Choose a job whose company has no public board | It says no form could be matched, shows the log, and offers the saved posting and a careers search | partly: `find_posting::only_a_single_clear_match_is_picked` |
| 7 | **Find it again** on a matched form | It is read again; saved listing links are kept | partly: `forms::links_are_kept_beside_the_form` |

### Command line

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | `uv run ats fetch <a job link you picked>` | `jobs/applications/<slug>/` holds the posting, the form and the questions mapped to your answers | partly: `ats::parse_url`, `clients::greenhouse_list_and_job` |
| 2 | The same link with `?gh_jid=` on a company's own site, without `--board` | It asks you to add `--board` | `ats::parse_url_errors` |
| 3 | A Workday or iCIMS link | It says there is no public form feed | `ats::parse_url_errors` |

## Not covered by the automated tests

- The real hiring platforms: the tests use saved responses. Fetch only jobs you chose, one at a time.
- Nothing submits a form; you do that on the company's site.

[What it does](../features/prepare.md) · [All testing guides](../new-version-testing.md)
