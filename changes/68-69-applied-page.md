- **Follow-ups on the Applied page** (#68): a follow-up date per application
  (suggested from the `applied` scorer's staleness rules), a "Follow-up due" filter and
  count, and calendar reminders (`.ics`, one row or every due one) generated in the
  page. Kept in an optional `follow_up` column of the application log.
- **Interview stages** (#69): screen, technical, onsite, offer or other, each with a
  date and a short note, edited on the Applied page as a small timeline; adding the
  latest stage moves the status along (Interviewing / Offer) and sets `updated`. Kept
  in an optional `stages` column (`screen:2026-01-05; technical:2026-01-12:note`).
- Both columns are added to the log's header only when first used; logs without them
  load and are written unchanged. `uv run applications` checks them (dates, stage
  names) and keeps them when tidying.
