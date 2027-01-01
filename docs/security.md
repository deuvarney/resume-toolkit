# Security review

Do this once for every version, and after a change to the local server, to how pages show outside text, or to the
CI workflows. Add a dated entry under Reviews.

## Checklist

| # | Check | Expected |
|---|---|---|
| 1 | Server: who can ask | Listens on this machine only; other host names, other sites' requests and requests without the key are refused; a change needs the `X-RTK` header |
| 2 | Server: files | Only the pages' own files can be read or written; no path leaves a served folder; documents are served sandboxed |
| 3 | Server: commands | A fixed list, each value checked, nothing passed to a shell |
| 4 | Pages | Text from postings, feeds and files is added as text, never as HTML or script; links from data are `https` only; copied commands are quoted |
| 5 | Exports | Feed text can't become a spreadsheet formula or add calendar lines |
| 6 | Dependencies | `make audit`, and `npm audit` in `storybook/`: each finding fixed or recorded |
| 7 | GitHub Actions | Token permissions are the least needed; third-party actions are pinned to a commit |
| 8 | Personal data and secrets | `tests/test_privacy.py` passes; secret scanning has no open alerts; the demo is built from made-up data |

**Automated in CI:** the dependency audit, the privacy guard's own tests, and the server's and pages' safety tests.
GitHub scans for secrets and blocks pushes that carry one. **By hand:** the rest of this list. The guard's search
for your own details only works where your private files are, so it runs in the pre-commit hook, not in CI.

## What is accepted

- Whoever holds the address the server prints can change settings, and settings can name plugin folders that a run
  loads. Treat the address like a password.
- Browsers share cookies across ports, so another server running on your machine, if you open it in the same
  browser, is sent the server's key cookie.
- The server lets the pages read and write your private files, the applicant profile among them, and shows answers from
  your answer bank in Prepare, where an answer can also be edited and saved back (with a backup).
- `tests/test_privacy.py` skips two vendored files (checked by hash) and picture data.

## Reviews

### 2026-12-31 (before 0.0.3, what changed since the review below)

The visual walkthrough and its CI job, the pull request labels, how the server resolves document paths, and the
fixes made alongside them. Checked by reading the changes, with `make audit`, `npm audit` in `storybook/`, the
privacy guard and GitHub secret scanning.

| Finding | Severity | Handled |
|---|---|---|
| Stopping the walkthrough left its local servers running, on made-up data, each with its own key | Low | Fixed: they are stopped with it |
| The base branch's name was pasted into a shell line in CI | Low (needs write access to name a branch) | Fixed: passed through the environment |
| The `skip-tests` and `automerge` labels together merge without tests | Low (only people with triage access can label) | Accepted: it is what was asked for |
| Moderate advisories in Storybook's development packages | Low | Still open (#182) |
| Automatic dependency update alerts are off for the repository | Low | Still open: a repository setting for the owner |

No findings elsewhere: a document must still really be inside `base/` or `tailored/`, whatever links lead to it,
with a test; the workflows that run for a pull request from a fork get a read-only token; the walkthrough uses only
the sample files, and what it uploads shows nothing else. `make audit` was clean and there were no open secret
scanning alerts.

### 2026-12-30 (before 0.0.3, what changed since the review below)

The application form lookup and answer editing in Prepare, the listing links, the Posting tab, the Toolkit page,
the role focus scorer and the release workflow. Checked by reading the code, with `make audit`, `npm audit` in
`storybook/`, the privacy guard and GitHub secret scanning.

| Finding | Severity | Handled |
|---|---|---|
| A saved answer with a lone carriage return could add headings or fields to the answer bank | Low (needs the server's key) | Fixed, with a test |
| Question labels from a company's form are saved in the answer bank, which an AI agent may later read | Low (one line, cut at 80 characters in the heading) | Accepted: read bank text as data |
| Listing links may be `http` as well as `https` | Low | Accepted: they open in a new tab with no opener |
| Moderate advisories in Storybook's development packages | Low | Still open (#182) |
| Automatic dependency update alerts are off for the repository | Low | Still open: a repository setting for the owner |

No findings elsewhere: the form lookup only asks the Greenhouse, Ashby and Lever hosts, whatever link is pasted;
it reads and writes only beside saved forms and in the answer bank; demographic and consent answers are never
saved; new page text is added as text; role focus words are escaped before matching. `make audit` was clean and
there were no secret scanning alerts.

### 2026-12-29 (before 0.0.3)

Items 1 to 8 checked by reading the server and page code, with `make audit`, `npm audit` and a security lint.

| Finding | Severity | Handled |
|---|---|---|
| A company or title from a feed could start like a spreadsheet formula in the application log | Low | Fixed |
| Rendered `.html` documents were served on the server's address with no sandbox | Low (their text is escaped) | Fixed: sandboxed |
| Third-party actions were pinned by tag | Low | Fixed: pinned to a commit |
| Moderate advisories in Storybook's development packages | Low (both are about the development server; the demo publishes only a static build) | Upgrade filed (#182) |
| Automatic dependency update alerts are off for the repository | Low | Open: a repository setting for the owner |
