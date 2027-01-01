# New version testing, and what to check before a release

The toolkit has three ways in, and a change can work in one and break in another:

| Entry point | What differs |
|---|---|
| **Disk**: `jobs/index.html` in your home folder | No server: files are connected through the browser, commands are copied |
| **Server**: `make serve` | Files are already connected; Run, Prepare and the document editor work |
| **Demo**: a static site | A made-up user; some features are simulated ([demo-mode.md](demo-mode.md)) |

## Guides, one per feature

Each has the code it covers, its automated tests, the manual steps with their expected results, and what the tests
miss. **When you add or change a feature, update its guide in the same change.** A new feature gets a new file and a
line here, with a matching page in [features/](using-the-pages.md) saying what it does. `tests/test_testing_guide.py` fails if a test file is in no guide, or a guide names something that is gone.

| Guide | What it covers |
|---|---|
| [Setup, config and privacy](testing/setup.md) | A fresh clone, `toolkit init`/`check`, the privacy guard |
| [Job watcher and sources](testing/job-watcher.md) | Runs from the command line and from a page |
| [Scoring, filtering and signals](testing/scoring.md) | Fit score, deal breakers, role focus, location, ratings, layoffs |
| [Results page](testing/results.md) | Pills, dates, filters, views, card actions, shortcuts |
| [Edit profile from a job](testing/profile-editing.md) | The pencil |
| [Profiles page](testing/profiles.md) | Settings, review and save |
| [Applications](testing/applications.md) | Statuses, follow-ups, tidying the log |
| [Files and page data](testing/files.md) | Connecting files, backups, restore |
| [Prepare](testing/prepare.md) | Application forms and saved answers |
| [Documents](testing/documents.md) | Rendering, checks, rules, the editor |
| [Toolkit page and server](testing/toolkit-page.md) | The server's commands and safety |
| [Demo site](testing/demo.md) | Building it, tours, what is simulated |
| [What's new](testing/whats-new.md) | The highlights dialog |
| [Look, keyboard and accessibility](testing/look-and-access.md) | Every page |

**The "Automated by" column** names the tests behind each step, as `file::test` without the `test_` prefixes
(`viewer_views::compare_two_jobs_side_by_side` is in `test_viewer_views.py`). A test uses made-up data and clicks
from inside the page, so a named step can still be worth a look. **partly** means the test covers only some of the
step; **manual** means nothing does. Short of time, do the `manual` and `partly` steps first.

## Automated tests

| When | Run | Expected |
|---|---|---|
| While working | the command at the top of the feature's guide | All pass |
| Every commit | the pre-commit hook (`make hooks`, once) | Privacy guard, lint, format, types, READMEs and fast tests pass |
| A commit that needs every test | `FULL_TESTS=1 git commit` | The hook runs the whole suite instead |
| Before a pull request | `make check` (10 to 20 minutes) | All pass, including headless Chrome and your own baselines |
| Pull requests and `main` | CI (`make ci`) | Green, including the changelog fragment and dependency audit |
| Before a version | `make check`, `make audit` | All pass, and CI is green on `main` |

### Pull request labels

| Label | What happens on GitHub | Expected result |
|---|---|---|
| (none) | CI on Linux: every test but the PDF and one-page ones, plus Storybook | `check` and `storybook` pass |
| `full-tests` | Also the whole suite on macOS | A `full` job passes too. Use it for document, rendering or font changes, and before a version |
| `skip-tests` | No tests and no Storybook build; lint, types, changelog and audit still run | For changes that can't break anything, such as prose. `full-tests` wins over it |
| `visual-check` | Also runs the visual walkthrough on macOS and attaches the report to the run | A `visual` job; download `walkthrough` and open `report.html` |
| `automerge` | Squash-merges once the jobs pass, then runs CI and publishes the demo from `main` | The pull request is merged with no click |

Only people with triage access can add labels. `automerge` leaves forks and drafts alone. It can't merge a change to
`.github/workflows/`: merge that one by hand. With `skip-tests` as well, untested code reaches `main` and the demo;
the run on `main` still tests it, but only after the merge.

Rules for writing them:

- A change to a page needs a page test. A change to what the demo shows needs one for the demo too.
- Run one long suite at a time. Headless Chrome times out under load.
- Headless Chrome with a virtual clock may never draw a frame: don't write a test that waits for a
  resize, an animation or a lazy redraw. Call the handler instead.
- A test that fails only now and then is a bug: note it on the flaky-test issue, don't only rerun it.
- Never put real details in a test.

## Visual walkthrough (opt-in)

```
make walkthrough                                                    # every step; about a minute on 4 cores
node --experimental-websocket scripts/walkthrough/run.mjs --only prepare,results#2   # some of them
make walkthrough ARGS="--jobs 1"                                   # one at a time
```

It does the browser steps of the guides on a throwaway home folder with made-up jobs, using real mouse and keyboard
events, so a button covered by something else fails. It screenshots each step, records console errors and writes
`walkthrough-out/report.html`. Nothing else runs it: ask with the command or the `visual-check` label. A step named
`results#6` is the sixth step of [testing/results.md](testing/results.md), counted across its tables. **Look through
the screenshots:** a step can pass and still look wrong. It does not cover the demo, a page opened from disk, or
Chrome's file pickers.

**Every step stands alone.** It starts from a fresh copy of the home folder with the browser's storage cleared, and
sets up what it needs, so it passes by itself and in any order (`--shuffle 7` runs a shuffled one). Up to 5 run at once,
or as many as the machine has cores if that's fewer.

Needs Node 20.10 or later.

## Manual tests

Run every guide before a version; run the touched feature's guide before merging a change to it.

Use made-up data only. Never test a release, or take screenshots, with your own files.

| # | Set up once | Expected result |
|---|---|---|
| 1 | `export RESUME_TOOLKIT_HOME=$(mktemp -d)`, then `uv run toolkit init` | The sample user's files are in the folder |
| 2 | `uv run jobwatch --profile feeds --max-jobs 5 --no-open` | "0 errors", and `jobs/index.html` in the folder |
| 3 | `make serve`, in the same terminal, and open the address it prints | The results page loads with no "connect" prompt |
| 4 | `uv run python scripts/build_demo.py` | It ends "cards written" |

Commands in the guides assume `RESUME_TOOLKIT_HOME` is set as above, and paths such as `base/…` or `jobs/…` are
inside that folder. On every page, keep the browser console open: **no errors** is part of every expected result.

## Cutting the version

| # | Step | Expected result |
|---|---|---|
| 1 | Run every guide above | Anything left open is filed, and fixed or moved to a later version |
| 2 | Add the version's highlights to `packages/outputs/src/rtk_outputs/whats-new.js`; smaller changes go in the release notes | A test fails if a released version has no highlights |
| 3 | Do the [security review](security.md) and add its entry | Every finding is fixed, filed or accepted |
| 4 | Bump versions (see [VERSIONING.md](../VERSIONING.md)) and run `uv run toolkit changelog --collect` | `CHANGELOG.md` has the version; `changes/` holds only its README |
| 5 | Merge, then on the new `main` tag `vX.Y.Z` and push the tag | The `release` workflow publishes the GitHub release from the changelog |
| 6 | Open the deployed demo | It shows the new version and loads with no console errors |

When a page changes how it looks, retake its screenshot in `docs/testing/`, from the demo only.
