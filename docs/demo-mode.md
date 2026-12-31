# Demo mode (GitHub Pages)

A public demo of the **recommendation engine**: the real results and preferences pages, a
fictional user, and current listings from a few public company boards, scored by the real
scorers. Built by `scripts/build_demo.py`, published by `.github/workflows/pages.yml`.
Run it locally: `uv run python scripts/build_demo.py` then open `demo-site/index.html`.
The runs are saved in `demo-homes/` (git-ignored). **`--reuse`** rebuilds from them with no
requests to any board: use it after changing `demo/` or any page template.

## How it works

1. One home per demo profile (`demo-homes/`) is made from `examples/user/` (the fictional user) plus
   `demo/toolkit.toml`. Nothing is read from `user/`.
2. `jobwatch` runs once in each home (`backend`, `product`, `fintech`), on its
   own boards and with its own scoring. Postings that list no pay then get a made-up range, marked
   "(sample)" (about a quarter stay unlisted), and the engine re-scores the saved results, so the pay
   filters have something to filter and the scores stay the engine's own. The boards are listed in `demo/toolkit.toml`; they use
   the same public feeds, pacing and user agent as any run.
3. `demo-site/` gets the pages; one data file per sample day (the three runs together, which is what
   the page opens on); `data/runs.js` (each run type's own results on every day); and
   `data/persona.js` (the fictional user's base resume and story bank, from `examples/user`). Posting
   text is cut to a short excerpt; saved postings, logs and state files are not published. Every card
   links to the original posting.
4. `demo/demo-boot.js` gives the pages their own browser storage and removes file access (Chrome
   shares localStorage and IndexedDB between `file://` pages, so a local copy would otherwise
   show the visitor's real marks, notes and connected files). `demo/demo-files.js` then puts a pretend
   file system in its place (below). `demo/demo.js` adds the banner, a
   "Demo" marker, the run picker, the tour and the profile note; `demo/demo-prepare.js` adds the
   simulated Prepare; `demo/demo.css` styles them.

## Profiles and days

A **profile** (in `demo/toolkit.toml`) is the real thing: which sources a run reads, which checks drop
jobs and which scorers rank them. A visitor picks a **profile** on the results page. Three
map one to one to the demo profiles (`backend`, `product`, `fintech`; labels and what
differs are in `RUNS` in `scripts/build_demo.py`). **All boards** is the exception: not a profile, just
the three runs together, each card keeping the score its own profile gave it.

- **Switching** a run type (the radio buttons) shows that run's saved results on every day at once.
  Scores are exactly what the profile produced; nothing is rescored in the page.
- **Run job watcher** replays the picked run through the page's own live-run banner ("Reading listing
  pages", then "Checking job pages: N of M", cards arriving marked NEW). Nothing is fetched; the
  replay serves growing snapshots when the page polls for its day's data (`loadScript` is wrapped).
- **Profiles** shows the same profiles, plus `default`, the base profile all three extend (it is not a
  run type). A note there lists each run type with its profile and an "Open this profile" button.
- **Dates move with the calendar.** The build stamps the day it ran into `demo-boot.js`; in the browser every
  date in the data moves forward by the days since then, so the latest day is always today and an old
  build still looks fresh (`ANCHOR` in `demo-boot.js`; never backwards).
- **Sample days.** The boards only show what is open today, so the day split is made up: each run's
  cards are spread over four days (40/30/20/10%), the newest postings on the latest day. Only the
  found date is invented; the banner says so (`SAMPLE_DAYS` in `scripts/build_demo.py`).

To add a run type: add a profile to `demo/toolkit.toml`, an entry in `RUNS`, and rebuild.

## The Files page (a pretend disk)

The pages read and write real files through the browser's File System Access API, which only Chrome and Edge
have. The demo provides the same API over a small virtual disk kept in this browser (`demo-files.js`):
`showDirectoryPicker`, `showOpenFilePicker` and `showSaveFilePicker` return handles with `getFile`,
`createWritable`, `getFileHandle`, `getDirectoryHandle` and `entries`, so the pages' own code (connecting,
the status checks, writing rows with a backup first, Restore, saving preferences) runs unchanged, in every
browser, against a made-up home folder: `toolkit.toml` (the demo config), `reference/applications.csv` and
`reference/company-ratings.csv` (the sample user's; `data/vfs.js`). Files live in `localStorage` under the demo's
own prefix; the pages keep their connections in IndexedDB, where a pretend handle is stored as a small
reference and revived on read. Nothing touches the visitor's disk, and the dates in the seed files move with
the calendar like everything else.

## The Answers page (a prototype of #105)

`answers.html` (the demo's own page, copied next to the results page; tab "Answers") is what the answer bank could look
like as a page. It reads and writes the toolkit's own answer files on the pretend disk (`demo-answers.js`), in the real
layout (`reference/answers/<topic>.md`, one `## label` entry with `Key: value` lines and text), so Prepare and the page
share one source of truth:

- **Answer bank:** every entry with its wording, status and text. Saving rewrites only that entry; every other byte of
  the file stays as it was (tested against the sample files). New answers can be added.
- **Per-profile answers:** pick a profile and an answer can be overridden for it. The override lives in
  `reference/answers/profiles/<profile>.md` (same format), shared answers stay untouched, and "Use the shared answer"
  drops it. The demo seeds a product and a fintech version of "why this company". Each card in the results knows which
  profile's run found it, and Prepare answers with that profile's answers.
- **Question queue:** the rows of `open-questions.md` (a few more than the sample has). Answering one writes an approved
  entry (an `Answer:` line, or text for a longer one) and removes the row; skipped ones wait.
- **Base documents:** shown as documents, not text files: the resume as a one-page page (with a budget meter), the cover letter
  as a letter (the parts filled in for each job are marked), and the skills export as rendered markdown with a Preview /
  Markdown toggle. Editing opens the text beside a live preview, with a dated copy kept on save; each can be downloaded as
  text, or all together in one file. Prepare reads the resume from the disk, so an edit changes the tailored resume.
- **Import:** paste a resume to see what the real agent skill would propose: the skills it names (from the Browse-terms
  catalog; ambiguous words start unticked; a file can be chosen with our own button or dropped on the zone) go to `confirmed-skills.md` only when ticked and confirmed, and a resume in the
  toolkit's layout can replace the base (a dated copy first). PDF and Word are the agent skill's job, not the demo's.

The page is demo-only for now. When #105 is built for real, the answer files, the entry format and the per-profile file
layout carry over unchanged; the page code moves into `packages/outputs/`.

## Welcome and engineering page

A first-time visitor gets a **welcome dialog** (`demo-welcome.js`): what the project is for and an animated
walkthrough (find, filter, score, your AI agent, prepare, track; then previews of planned features, each badged
"not built yet" with its issue number) that plays once, can be paused or stepped through, and stays still for
people who ask for reduced motion. It is remembered in the visitor's browser; Settings > "Show the welcome" opens it
again, and "Reset the demo" forgets it. The **engineering page** (`engineering.html`) holds the architecture, workflow
diagrams and roadmap, linked from the welcome, the banner and Settings. Update it, and the
welcome's preview scenes, when the architecture or roadmap changes: a preview that ships loses its badge.

## What to do next

The banner's **Next steps** button (with a count) opens a short, ordered panel: one **Start here** action, a few **Then**
ones, and a small "Done recently" log, so a visitor with many pages in front of them has one place to start
(`demo-next.js`). The steps come from state the demo already has: whether the tour was taken, matches nobody has looked at,
whether Prepare was opened, the question queue, draft answers, applications that need a follow-up, whether files are
connected, an over-budget base resume, and pages not yet visited. Each step goes away when its condition stops holding, and
"Not now" sets one aside (it can be brought back). Nothing is stored anywhere but the visitor's browser. It prototypes a
guide the real pages could carry; how that would work for real users (a CLI summary, run alerts, quiet by default, providers
a plugin can add) is issue #110.

Clicking a step's button counts as doing it (opening the queue does not empty it, but the step leaves the list), and an
open panel and the banner count refresh whenever the state changes (also when you return to the page).
A finished step moves to a collapsed **Done (N)** list, each with a "Do it again" button (it leaves that list if it turns up
as a to-do again). The panel's footer has **Reset the list…** (asks first; forgets what is done, set aside and visited, and
brings the tour back) and a link to Settings.

## Settings

A gear button on every demo page opens `settings.html` (`demo-settings-page.js`). It holds the **theme switch** (System, Light,
Dark; the other pages no longer show it), the Next steps options (show or hide the banner button, the list summary, reset the
list) and **Reset the demo…**, which clears every change the visitor made in the browser (pretend disk, marks, notes,
settings) after a confirmation. The real pages keep their own theme switch; this move is demo-only.

The demo opens in the **light** theme, once: a visitor who later picks System or Dark keeps that choice.

## Prepare and the tour

**Prepare** stages the real steps, then shows four tabs generated in the page from the card's own
scoring data and the sample resume: *Fit* (why it was recommended, your stack in the posting, what is
missing); *Questions* (answer-bank answers, the pay rule, drafted "why us" versions, and the
demographic questions that are never filled); *Resume* (a one-page preview of the tailored resume:
bullets reordered by how much of the posting they cover and marked, matched skills first and
highlighted, skills the base resume lacks left out and listed, the length check); *Cover letter*
(the template's structure, three stories with results chosen by coverage, a word-count check). Each
document can be **downloaded** as plain text in the toolkit's own format (`Resume_<Company>.txt`,
`CoverLetter_<Company>.txt`) or **saved as a PDF** (a clean copy printed from
the browser). It is a labeled sample for a made-up user.

There is a **tour for every page**: the banner's button tours what you are looking at (Jobs, Applications,
Files, Documents, where it opens each tab, and Profiles, where it opens each settings section), and the Prepare dialog has its own
("Tour this"). One engine runs them all (`startTour` in `demo.js`); a step can open a tab or section first,
and a step whose area isn't on the page is skipped.

## What is real and what is simulated

| Area | In the demo |
|---|---|
| Listings, filters, scores, "why this score", skills, views, notes, marks | Real (the same page and engine); notes and marks stay in the visitor's browser |
| Edit profile (the pencil on the results page) | Real, on the pretend folder, which the demo connects by itself. Descriptions are excerpts, so fewer technologies are found in them |
| Per-run-type scoring | Real: each run was scored by its own profile |
| Welcome dialog, engineering page | Demo only: they explain the project; the toolkit's own pages do not have them |
| Local server and its Toolkit tab | Not in the demo (a static site has no server); the engineering page describes it |
| Days | Sample: the split of each run over four days is made up, and the dates move forward so the latest is today |
| Salaries | Sample: postings that list no pay get a made-up range marked "(sample)"; scores and filters use it |
| Profiles page | Real page on the fictional config; changes cannot be saved to a file |
| Files tab (connect a folder or file, backups, Restore, saving preferences) | **Simulated disk**: the pages' own file code runs against a pretend home folder kept in this browser (`demo-files.js`), so it works in every browser and touches nothing real |
| Run job watcher | **Simulated**: saved results of the chosen run type, replayed as a live run |
| Watching a run (progress bar, cards sliding in) | **Simulated**: the replayed run uses the results page's own live view. The spinning Run button and the reopenable log belong to `toolkit-server` |
| Storybook (footer link) | **Real**: the controls and layouts from the shipped files (`storybook/`), published when the build is given `--storybook`; no link otherwise |
| Prepare application | **Simulated**: a labeled sample for a made-up user (questions answered from the answer bank, tailored resume, cover letter), downloadable as text or PDF |
| Answers page | **Prototype**: a working view of the answer bank on the pretend disk; the resume import only shows what the agent skill would propose |
| Click the page preview to open its setting | **Real**: the server's own script (`preview-click.js`), on the demo's preview |
| Documents page (the local server's editor) | **Simulated**: the server's own page on sample documents; saves stay in this browser, the page is drawn with the classic format's own stylesheet; what content rules change in the text (trimming, rewording, placeholders) is a marked estimate (`demo-preview.js`, also used by Prepare). Resume profiles: the default plugin's, exported at build time (`data/rules.js`); your changes stay in this browser. The Layout tab's layouts are the real ones, exported with the profiles |
| Editor: Compare, Posting, Mark as sent, Word copy | Compare is **real** on the sample documents. Posting is **simulated** with one made-up posting. Marks stay in this browser. The Word copy is **simulated**: nothing is rendered |
| Running commands from the pages (the local server's Run, Toolkit tab, form reading) | Not in the demo |
| Resume and cover letter rendering (PDF/Word), fetching a real application form | Not in the demo; the toolkit does them locally |
| Prepare's posting comparison, question tabs and editing answers in place | Simulated: the comparison always agrees, and an edit lasts only while the window is open |

The hook is `window.JOBWATCH_DEMO` (`prepare`, `tip`), read in `viewer.html`. When the real
features get a demo version, replace the generation in `demo-prepare.js` with real output from a
fictional-user run; the dialog stays.

## Rules

- **No private data.** Inputs are the fictional sample, `demo/`, and public feeds. `tests/test_demo.py`
  checks the demo's tracked files against the private identifying strings.
- **Third-party text is shortened** (a card keeps about 320 characters) and always links to
  its source. Do not publish full descriptions. A board's operator can ask to be removed:
  delete its entry from `demo/toolkit.toml`.
- **Text from boards goes into the page with `textContent` only**, never as HTML.
- **Pace:** the build uses the boards source as it is: its request floors and caps apply.
  It runs weekly and on changes to the demo, not more often.

## Adding a feature

A page feature is not finished until the demo shows it honestly: the page needs it to work
without a server, or `demo.js` simulates it with a labeled sample, the table above gets a row, and
the tour mentions it if it is something a first-time visitor would not find on their own.

## Deploying to GitHub Pages

`.github/workflows/pages.yml` builds the site and publishes it. It runs on a push to `main` that touches the demo
(its files, the sample user, `packages/`, the build script or the workflow), every Monday so the listings stay
fresh, and on demand (Actions > pages > Run workflow). The steps: install (`uv sync --locked`), build
(`scripts/build_demo.py demo-site`, which fetches the boards, scores them and **checks the finished site**), check it
again (`--verify`), upload, deploy. Nothing is uploaded unless every check passes (a build with no listings exits 2,
a site that is incomplete, has long descriptions, saved postings or local paths exits 3), so the last good site
stays up. No secrets are needed.

**One-time setup** (repository Settings > Pages > Build and deployment > Source: **GitHub Actions**; or
`gh api -X POST repos/<owner>/<repo>/pages -f build_type=workflow`). The site is then at
`https://<owner>.github.io/<repo>/`. It uses only relative links, so the project path needs no setting.

**Notes**
- The `github-pages` environment only deploys from the default branch, so the first deployment is after the
  workflow reaches `main`; run it from there with `gh workflow run pages.yml`.
- GitHub runners fetch the public boards like any other client: same user agent, pacing and request caps. If a
  board starts refusing, remove it from `demo/toolkit.toml`.
- Check a build before pushing: `uv run python scripts/build_demo.py --reuse` then open `demo-site/index.html`, and
  `uv run python scripts/build_demo.py --verify demo-site`.
- To take the site down: Settings > Pages > Unpublish, or `gh api -X DELETE repos/<owner>/<repo>/pages`.
