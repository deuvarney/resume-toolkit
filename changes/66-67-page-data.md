- **Page data file** (#66): marks, notes, snoozed companies, saved views and alert
  settings are saved automatically to `jobs/marks.json` in the connected home folder
  (or a file you choose in Your files), with the same backups as the CSVs, and read
  back when the page opens or comes back into view. Entries merge three ways against
  the copy this browser last synced (a removal sticks; changed on both sides, the
  newer wins; otherwise you pick). The file uses the Export format; Export now also
  carries alert settings. Nothing changes without a connected file.
- **Questions ready** (#67): a card whose application form was read with
  `uv run ats fetch` links its question list ("📝 Questions ready") and drafted
  answers. The viewer output writes `data/forms.js` and matches cards by posting /
  apply URL or job ID.
