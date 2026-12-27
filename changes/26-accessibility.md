- **Accessibility pass** (#26): axe-core runs in the page tests (tests only, vendored
  under `packages/outputs/tests/vendor/`) on every page, dialog, menu and the calendar
  in both themes, with no serious or critical findings left. Fixed: muted-text and
  count contrast in both themes, the calendar as a real grid (rows, column headers,
  day labels that match what's shown), labels that hid visible text (snooze, follow-up
  chips), focusable scroll areas, a "No rating" icon role. Added: a skip link on each
  page, keyboard Up/Down/Home/End/Escape in menus, skill-chip meanings in text (✗ / ⚑
  and screen-reader words), live runs announced by phase instead of every count, a
  switch to turn single-key shortcuts off, and reduced motion for every animation.
- **Theme switch**: System / Light / Dark in the top bar of every page, kept per
  browser (`rtk.theme`), applied before the first paint; native controls follow it.
- **Fix: backups and connections made right after opening a page** were overwritten
  when the browser's storage answered late (common on `file://` pages): stored backups
  are now merged in by time, and a connection made in the meantime is kept.
