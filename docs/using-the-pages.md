# Using the pages

A short guide to the results page and what sits around it. Screenshots show the made-up user from the demo.

The pages work two ways, on the same files. **Opened from disk** (`jobs/index.html` in your home folder), they
need you to connect your files before they can save anything, and they show commands for you to copy.
**Served** by `uv run toolkit-server`, your files are already connected and the buttons run things for you
([what differs](../packages/server/README.md)).

## Read your matches

![The results page](testing/jobs.png)

- Jobs are grouped by the day they were posted, each with a fit score. **Why this score** lists every part of it.
- The pills above the list narrow it (new, high scores, fully remote); the date button picks a day or a range.
- On a card: **Description** shows the posting, **Note** keeps your own text, **Interested** marks it, and
  **Applied** adds it to your application log.
- Press `?` for the keyboard shortcuts.

## Teach it from what you see

![Choosing what to say about a skill](testing/edit-profile.png)

The pencil (**Edit profile**) turns the cards into controls:

- Click a skill and say **I have this**, **Deal breaker**, **Less preferred** or nothing, for every profile or
  only some.
- **Title words…** marks words in a job title as wanted or excluded.
- A card's location opens your home states and commute places.
- In a description, select words and choose **Use selected text…** to add them as a skill, title word or place.

Only claim skills you have: they are what your matches and documents are built from. Every save can be undone.
For everything else (scoring, sources, profiles), use **Profiles**.

![The Profiles page](testing/profiles.png)

## Apply

![The document editor](testing/editor.png)

**Prepare** on a card gathers the application's questions, your resume and your cover letter for that job.
**Documents** is where you edit them, with a preview, length checks and the fit on one page. **Mark as sent**
locks a document so that what you sent stays as it was. Editing and rendering need the server (or, from disk,
your own editor and `uv run resume-render`). You submit applications yourself.

## Keep track

![Applications](testing/applications.png)

**Applications** holds each role's status, follow-up date and stages, and offers a calendar file.

## Your files

Everything saves to your home folder. **Files** shows what is connected and restores the dated backups a save
leaves. Those backups sit beside the originals, so
[keep a second copy of the folder](../README.md#backing-up-your-home-folder).

The gear menu has the theme and **What's new**.
