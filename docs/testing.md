# Testing, and what to check before cutting a version

The toolkit has three ways in, and a change can work in one and break in another:

| Entry point | What differs |
|---|---|
| **Disk**: `jobs/index.html` in your home folder | No server: files are connected through the browser, commands are copied |
| **Server**: `make serve` | Files are already connected; Run, Prepare and the document editor work |
| **Demo**: a static site | A made-up user; some features are simulated ([demo-mode.md](demo-mode.md)) |

## Automated tests

| When | Run | Expected |
|---|---|---|
| While working | `uv run pytest packages/<name>` | All pass |
| Every commit | the pre-commit hook (`make hooks`, once) | Privacy guard, lint, format, types, READMEs and fast tests pass |
| Before a pull request | `make check` (10 to 15 minutes) | All pass, including headless Chrome and your own baselines |
| Pull requests and `main` | CI (`make ci`) | Green, including the changelog fragment and dependency audit |
| Before a version | `make check`, `make audit` | All pass, and CI is green on `main` |

Rules for writing them:

- A change to a page needs a page test. A change to what the demo shows needs one for the demo too.
- Run one long suite at a time. Headless Chrome times out under load.
- Headless Chrome with a virtual clock may never draw a frame: don't write a test that waits for a
  resize, an animation or a lazy redraw. Call the handler instead.
- A test that fails only now and then is a bug: note it on the flaky-test issue, don't only rerun it.
- Never put real details in a test.

## Manual tests, before a version

### Set up (once per version)

Use made-up data only. Never test a release, or take screenshots, with your own files.

| # | Step | Expected result |
|---|---|---|
| 1 | `uv run python scripts/build_demo.py` | It ends with "cards written". It reads a few public job boards |
| 2 | Make an empty folder, then `RESUME_TOOLKIT_HOME=<folder> uv run toolkit init` | The sample user's files are in the folder |
| 3 | `RESUME_TOOLKIT_HOME=<folder> scripts/jobwatch.sh --max-pages 3` | The run finishes without errors and writes `<folder>/jobs/index.html` |
| 4 | `RESUME_TOOLKIT_HOME=<folder> make serve`, and open the address it prints | The results page loads with no "connect" prompt |
| 5 | Open `demo-site/index.html` in a private Chrome window | The welcome dialog opens |

On every page you visit below, keep the browser console open. **Expected: no errors.**

![The demo's welcome dialog](testing/welcome.png)

### 1. Jobs list (disk, server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | Open the results page | Jobs are listed, grouped by posting date, with a score on each card |
| 2 | Click each pill above the list (new, 70+, fully remote) | The list narrows, and its count equals the number on the pill. Click again to clear |
| 3 | Open the date button and pick a range | Jobs from every day in the range are listed |
| 4 | Change Sort, then type a company name in the filter box | The order changes; only that company remains |
| 5 | On a card, open "why this score" | Every part of the score has a line |
| 6 | Click Description, add a Note, click Interested, then reload | The posting text showed; the note and the mark are still there |

![The results page](testing/jobs.png)

### 2. Edit profile (disk, server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | Click the **pencil** (tooltip "Edit profile") | It is highlighted, the skills shown are outlined ("+N more" still opens the rest), and each title has **Title words…** |
| 2 | Click a skill | The dialog offers **Save for** (every profile, or chosen ones) and four choices |
| 3 | Choose **I have this** | Server, demo, or disk with files connected: "Saved to toolkit.toml" with **Undo**. Nothing connected: a box with the lines to paste |
| 4 | Open `toolkit.toml` | The skill is in `my_skills`, your comments are still there and the changelog has a new line |
| 5 | Repeat with **Only these profiles** and one profile ticked | The change is under `[profiles.<name>.plugins…]`; the shared settings are unchanged |
| 6 | Choose **Deal breaker**, then **Less preferred**, for one skill, then **Undo** | It is only ever in one list; undo restores the last state |
| 7 | **Title words…**: mark a word, a pair, and a phrase you type, **Excluded** or **Wanted** | Each is in `exclude_words` or `area_words` |
| 8 | Click a card's location; add a home state | The dialog lists home states and commute places; `reference/applicant-profile.toml` has the new state |
| 9 | With the pencil on (the buttons are hidden otherwise), on a warning, a "Less preferred" note, a rejected row and an outside-the-US row, use its **Change…** button | The matching setting opens |
| 10 | Open **Description** on a card, with and without the pencil; select some words and click **Use selected text…** | Your skills, deal breakers and places are coloured, with a key. While editing, other technologies are underlined, and the dialog asks whether the text is a skill, a title or a place. The demo shows an excerpt only |
| 11 | Turn the pencil off | The cards look as before |

![Choosing what to say about a skill](testing/edit-profile.png)

### 3. Run the job watcher (server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | Click **Run the job watcher** (demo: **Run job watcher**) | The button shows a running state and jobs appear while it runs |
| 2 | Server: open the progress dialog, close it, open it again | The log is still there |
| 3 | While it runs, try to start another | It can't be started |
| 4 | Server: run again and click **Stop** | It stops, and jobs already checked are kept |
| 5 | When it finishes | The banner counts new matches apart from new rejected jobs, and agrees with the pills |

### 4. Documents and Prepare (server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | On a job card click **Prepare** | Questions, resume and cover letter for that job |
| 2 | Open **Documents**, choose the base resume, change a word in **Text** | The page preview updates; **Save** becomes available |
| 3 | Visit **Rules**, **Layout** and **Design**, change one setting in each | The preview follows, and the changed setting is marked |
| 4 | Click a heading in the preview | It offers to open the setting that controls it |
| 5 | Open **Checks**, **Compare** and **Posting** | Lengths and warnings; differences from the base; what the posting asks for |
| 6 | **Generate PDF** | Server: a one-page PDF to open. Demo: says what is simulated |
| 7 | **Mark as sent**, then try to edit; then unmark | The file is locked and says so; after unmarking it can be edited |

![The document editor](testing/editor.png)

### 5. Applications (disk, server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | On a job card click **Applied** | It appears under **Applications** (disk: once your files are connected) |
| 2 | Change its status, add a follow-up date and a stage, then reload | Each is still there |
| 3 | Download the calendar file | It opens in a calendar with the follow-up |

### 6. Profiles (disk, server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | Open **Profiles** and change one setting | A bar with **Review & save** appears |
| 2 | Click **Review & save** | The change is shown before anything is written |
| 3 | Click **Save to toolkit.toml**, then undo (not connected: copy the lines) | The file matches what you reviewed, then what it was before |

![The Profiles page](testing/profiles.png)

### 7. Files (disk, demo), in real Chrome

| # | Step | Expected result |
|---|---|---|
| 1 | Disk: open **Files**, click **Connect folder…** and pick the sample home. Demo: just open **Files** | Each file shows as connected (the demo connects its pretend folder by itself) |
| 2 | Change a status in Applications | The file is written and a backup is listed |
| 3 | Click **Restore…** on the backup | The earlier content is back |

### 8. What's new (disk, server, demo)

| # | Step | Expected result |
|---|---|---|
| 1 | Open the results page in a private window | Disk and server: no "What's new" dialog on a first visit. Demo: it opens after you close the welcome |
| 2 | Open the gear menu and click **What's new in …** (demo: the Settings page) | A slide per feature, each with a picture |
| 3 | Use **Next**, **Back**, the dots and the arrow keys | Slides move; the last button is **Got it** and closes it |
| 4 | Turn on "reduce motion" in the system settings | No sliding or zooming |
| 5 | In a browser that used an earlier version, or saw older highlights, open the page | The dialog opens once, and not again after a reload |
| 6 | Click **Earlier versions** | Every version is listed, newest first |

![The What's new dialog](testing/whats-new.png)

### 9. Look, keyboard and accessibility

| # | Step | Expected result |
|---|---|---|
| 1 | Look over each page at desktop and tablet width | Nothing overlaps, is cut off or scrolls sideways |
| 2 | Switch the theme between light and dark | Text stays readable everywhere, dialogs included |
| 3 | Tab through a page, open a dialog and press Escape, press `?` on the results page | Focus is always visible, the dialog closes, shortcuts are listed |

### 10. Demo and tutorials

A version is not ready until the demo tells the truth about it.

| # | Step | Expected result |
|---|---|---|
| 1 | Compare the version's highlights with [demo-mode.md](demo-mode.md) | Each new feature works in the demo, or is listed as simulated or unavailable |
| 2 | Click **Tour this page** on every page and go to the last step | Each step points at something on screen and describes it correctly; the whole page behind it is shaded |
| 3 | Read the welcome dialog and the engineering page | They match what ships; anything marked "coming later" still is |
| 4 | Open **Next steps**, **What's real?** and the Storybook link | Each opens what it says |
| 5 | `uv run python scripts/build_demo.py --verify demo-site` | No problems reported |

![The guided tour](testing/tour.png)

## Cutting the version

| # | Step | Expected result |
|---|---|---|
| 1 | Finish every list above | Anything left open is filed, and fixed or moved to the next version |
| 2 | Add the version's highlights to `packages/outputs/src/rtk_outputs/whats-new.js` | A title, a line and a picture per feature, newest version first (pictures: crops of the demo in `whats-new-shots.js`). A test fails if a released version has none |
| 3 | Do the [security review](security.md) and add its entry | Every finding is fixed, filed or accepted |
| 4 | Bump versions (see [VERSIONING.md](../VERSIONING.md)) and run `uv run toolkit changelog --collect` | `CHANGELOG.md` has the version; `changes/` holds only its README |
| 5 | Merge, then on the new `main` tag `vX.Y.Z` and push the tag | The `release` workflow publishes the GitHub release from the changelog |
| 6 | Open the deployed demo | It shows the new version and loads with no console errors |

When a page changes how it looks, retake its screenshot in `docs/testing/`, from the demo only.
