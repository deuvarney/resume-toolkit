- **Results page redesign** (#92): one shared stylesheet, `shared.css` (type scale,
  spacing tokens, buttons, inputs, badges, ⓘ tooltips, dialogs), now used by the
  results, Applications, Files and preferences pages; the viewer output writes it next
  to `shared.js`.
  - Page tabs: Jobs · Applications · Files · Preferences (`#applications`, `#files`).
    One toolbar row: dates, Group by, search, sort, Filters, Views, Companies; the counts
    are one row of small chips (still quick filters); run details fold.
  - A **date calendar** replaces the Day menu: a month view with a dot under each date
    that has data (found days, or posting days from `data/dates.json` when grouping by
    posting date), sized and counted by jobs, the newest run's days marked; click a day,
    click another for the range, Cmd/Ctrl-click to add or remove days, or drag; presets
    Today, Last 7 days, This week, ★ Marked; full keyboard support. The pick goes in the
    URL: a day, `from..to`, or a list `#2026-12-19,2026-12-21` (the range loader accepts
    lists; each job once). Old links keep working; a day without data shows as empty.
  - Cards: score badge and salary on the side; status chips (new, applied, warnings)
    apart from quieter facts (workplace, location, level, dates); the score's main
    reasons in whole words with "why this score" for the full list; three labeled
    actions (Open, Prepare, Note) and a More menu (description, saved posting, company
    site, compare, tailoring request, research links, snooze); marks set apart.
    Shortcuts unchanged.
  - Dialogs: focus starts on the first control (not Close, no highlight), a one-line
    intro with ⓘ for the rest, the main action disabled when there's nothing to do,
    Filters in foldable sections that say what each is set to, a footer that's always
    visible, and the page behind doesn't scroll.
  - Applications page: statuses grouped (Active · Interviewing · Closed, from the log's
    own spellings) plus "need a follow-up" and "due"; the status is a coloured pill
    you click to change; the follow-up is a small chip that opens its date, suggestion,
    reminder and Clear; Applied and Updated share a column.
  - **Files page** (`#files`, replacing the "Your files" dialog): the home folder
    connection, then the application log, company ratings, layoffs file, page data
    (`marks.json`) and `toolkit.toml`, each with its path, status (via the folder, via
    its own file, not connected, permission needed, missing), when this browser last
    read and wrote it, the header check, its backups (dated copies beside it; versions
    in this browser with Download and Restore, which asks first and backs up the
    current text) and Choose / Allow / Disconnect. To save's "Connect your files", the
    Applications page and the preferences page ("All files…") open it. One handle store
    for both pages (`shared.js`).
  - Narrow screens: no horizontal scrolling; header, tabs, toolbar, cards, tables and the
    calendar reflow.
- **Preferences page**: each plugin's settings are a block of their own, with clearer
  section and block headings and more room between them.
