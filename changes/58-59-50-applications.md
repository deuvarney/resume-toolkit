- **Connected CSV files** (#58): the results page writes the application log, the
  ratings file and the manual layoffs file itself once you connect them (File System
  Access API in Chrome/Edge; no server): backup first (a dated copy beside the file
  when the home folder is connected, the last 20 versions in the browser), other rows
  untouched, header checked, undo from the toast. Copy-and-paste stays the fallback.
- **Applied page** (#59): "📋 Applications" in the Day menu lists the whole log with
  sorting, status / age / needs-follow-up filters and inline status and detail edits.
  The viewer also writes `data/applications.js` (a snapshot of the log) for it.
- **Applied button** (#50): checks the log before queueing a row ("Already logged on
  <date>", with "Add anyway") and writes straight to a connected log.
