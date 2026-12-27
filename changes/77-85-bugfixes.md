- **Prepare application quotes the URL** (#77): the copied `uv run ats fetch '<url>'`
  is one shell word, so a feed's URL with `&`, `;` or `$(...)` can't run anything when
  pasted; only `https://` links are offered.
- **Server errors aren't cached** (#78): 500, 502, 504 and other non-2xx responses
  (except 404) are no longer saved in the response cache, so the next run and the
  retry list (#3) ask the site again instead of replaying the error for a day.
- **A corrupt state file is kept, not overwritten** (#79): a day file or `seen.json`
  that can't be read is moved to `<name>.corrupt-<time>` and the run stops with a
  message (nothing is fetched); a corrupt `retry.json` is moved aside with a warning
  and the run goes on; `--rebuild` reports a corrupt day instead of a traceback.
- **Posting dates for Ashby and Lever, first publication for Greenhouse** (#80, #81):
  Ashby `publishedAt` and Lever `createdAt` give those jobs a posted date (they had
  none, so "Posted within" hid them); Greenhouse uses `first_published` instead of the
  last edit (`updated_at` only when it's missing). Applies to jobs fetched from now on.
- **`toolkit check` warns about unknown settings** (#83): a key in `[plugins.<name>]`
  that the plugin doesn't read (a typo such as `applied_befor_months`) is listed with
  a "did you mean", as is a section for a plugin that isn't installed. Plugins
  without defaults list their keys in `extra_settings`.
- **Ages and salaries** (#85): "A Minute Ago", "a day ago", "N weeks ago" and
  "N months ago" are read; "2M-5M" is millions (an "M" that starts a word, as in
  "Monthly", isn't).
  Annual figures above $1.5M (`MAX_PLAUSIBLE_SALARY`, often another currency) count as
  not listed, so they score neutral instead of earning the top salary points.
