- **Posted and found dates** (#47): every job gets `posted_at` (the source's own date
  when it has one, else the listing's "N hours ago" at fetch time) and `found_at` (the
  run that first saw it); older day files are backfilled from their run records when
  shown. The results page sorts by "Posted (newest)" or "Found (newest)" (`sort=age`
  still works, as Posted), filters "Posted / Found within", sorts undated jobs last,
  and cards say "Posted Dec 19 · found Dec 23".
- **Group by posting date and date ranges** (part of #16): a "Group by: Posted date /
  Found date" switch (default Posted) files each job under the day it was posted, up
  to 7 days before it was found; undated jobs, and dates outside that window, stay on
  the day they were found. After a 7-day run each posting day is in the Day menu.
  The Day menu also has "Last 7 days" and a custom from–to range (in the URL as
  `#2026-12-10..2026-12-16`); filters, sort and marks work across it. The viewer
  output keeps `data/dates.json` for the menu.
