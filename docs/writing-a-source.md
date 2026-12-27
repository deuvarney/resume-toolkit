# Writing a job source

A **source** is the plugin that finds jobs on one site. The job watcher engine
does everything else: it removes duplicates, runs the checks and scores, saves
postings, updates the live results page and recovers from crashes. A source only
answers two questions:

1. **What's listed?** `pages()` yields pages of jobs from the site's listing.
2. **What does this job say?** `details(job)` returns one job's description.

This repo ships `boards` (Greenhouse, Ashby and Lever company boards) and
`remotive`, `remoteok` and `himalayas` (public remote-job APIs), **one package
per site**, so installing a package is what makes a site available, and each
site's terms stay with its own code. What they share is in `rtk-source-kit`.
A source for any other site can live in its own folder or repo, outside this one,
and be loaded with `plugin_dirs`. Start from the template:
[`examples/source-template/`](../examples/source-template/). The shortest real
example is `packages/source-remoteok/`.

This repo doesn't vouch for any site's terms on your behalf. If you write a
source, checking that the site allows it is your responsibility.

## Before writing any code: may you read this site automatically?

Check, in this order, and write down what you find in the source's `terms`:

1. **Is there a published feed or API for this?** (an API page, RSS, a public
   JSON endpoint the site documents). Prefer it over reading HTML pages.
2. **The site's terms of use.** Look for "automated", "bots", "scrapers",
   "crawlers", "API terms". If the terms forbid automated access, stop. Don't
   build the source; raise it with the person who'd use it.
3. **robots.txt** for the URLs you'd request (and any `Crawl-delay`).
4. **What the feed asks in return.** Usually a link back to the listing, naming
   the site, a request limit, and sometimes using its Apply link unchanged.

A site that answers automated requests with a 403, a CAPTCHA or a bot check is
saying no. **Never work around it** (no browser user agents, no headless
browsers, no proxies).

## The interface

Subclass `rtk_core.api.Source`:

```python
from rtk_core.api import Page, RateLimited, Source

class MyBoard(Source):
    name = "myboard"               # used in profiles: sources = ["myboard"]
    api = 1                        # the plugin API this targets (see Versioning)
    description = "My Board remote jobs (public API)"
    terms = "Public API; link to the listing; ≤ 1 request/s. https://myboard.example/api"
    max_pages = 5                  # the most listing pages one run may read
    handles = frozenset({"days", "keywords", "location"})   # filters it applies itself
    defaults = {"max_requests": 10, "delay_seconds": [2.0, 4.0]}  # [plugins.myboard]

    def pages(self, days, max_pages):      # yield Page(number, total, jobs)
        ...
    def details(self, job):                # -> (description lines, extra fields)
        ...
```

### Jobs

Each job is a dict with at least the fields in `rtk_core.api.JOB_FIELDS`:

| Field | What goes in it |
|---|---|
| `id` | Unique across all sources. Prefix it: `"myboard:123"`. Dedupe is by this ID only. |
| `source` | `self.name` |
| `title`, `company` | as listed |
| `url` | the job on the **board's own site** (attribution); `https://` |
| `location` | the board's location text |
| `workplace` | `"Remote"`, `"Hybrid"`, `"In-Office"`, `"Remote or Hybrid"`…, or `""` if the board doesn't say |
| `level` | e.g. `"Senior level"`, or `""` |
| `salary` | `"150K-180K Annually"` (so salary scoring can read it), or `""` |
| `posted` | `"3 Hours Ago"` / `"2 Days Ago"`: use `rtk_core.util.posted_text(datetime)` |
| `top_skills` | comma-separated tags, or `""` |
| `industries` | a list, may be empty |

Optional: `is_us` (True/False) when the source knows better than the location
text does, `apply_url` when the board says which link Apply must use, and
`group` when one source reads several boards or feeds: the run's `max_jobs` is
then shared round-robin across groups instead of going to whichever is listed first.

### Descriptions

`details()` returns `(lines, extra)`. Lines are plain strings; headings start
with `"## "` and bullets with `"• "`, so the stack check can find the required
section. `rtk_source_kit.description_lines(html)` turns posting HTML into
that. If the listing already has the description, keep it from `pages()` and
return it here without another request.

### Settings

`defaults` are the source's own settings, read from `[plugins.<name>]` in
`user/toolkit.toml` (category, tag, board list, page counts, pacing). Validate
them in `setup()` and raise `rtk_core.plugins.PluginError` with a clear message.

Optionally describe them for the preferences page and `toolkit check` with
`settings_schema = {key: {"type": "int", "min": 1, "label": "...", "help": "..."}}`
(types and fields in `rtk_core.schema`). Undeclared keys get a type inferred from
`defaults`; only declared types are enforced by `toolkit check`. A `min_delay` floor
becomes the minimum of `delay_seconds` on the page automatically; the source still
enforces its floors itself.

## Shared filters

Every run hands each source a `rtk_core.api.Filters` (via `use_filters()`, before
`pages()`; read it as `self.filters`):

| Filter | Values | Who applies it |
|---|---|---|
| `days` | posting window | the source, if it can (list it in `handles`) |
| `workplace` | `any`, `remote`, `fully_remote` | the engine, on every job's `workplace` |
| `location` | `us`, `any` | the source, where the site can filter by country; `us_location` checks afterwards |
| `keywords` | list of search terms | the source, where the site can search (else its own default) |
| `max_jobs` | new jobs opened per source per run (0 = no cap) | the engine |

Where they're set (each layer overrides the one before):

```toml
[jobwatch.filters]                  # every source, every profile
workplace = "remote"

[profiles.feeds]
filters = { max_jobs = 10 }         # this profile

[plugins.himalayas]
filters = { keywords = ["frontend engineer"] }   # this source only
```

and `--days`, `--max-jobs` on the command line. A source should apply the
filters it lists in `handles` and ignore the rest; the checks (title, US
location, stack, eligibility) still decide about every job afterwards, so a
source never has to be perfect.

## Being polite

- Make requests through `rtk_source_kit.Http`. It sends an honest user agent, caps
  requests per run, pauses between requests, caches responses, and raises
  `Budget` on 429/503. Re-raise that as `RateLimited`: the engine stops the run
  politely and retries the unchecked jobs next time.
- Put **floors** in the class (minimum delay, minimum cache time, request cap)
  so a config can't lower them. Match the site's own limits (Remotive: ≤ 4
  requests a day becomes a 6-hour cache floor).
- Keep `max_pages` small. Prefer one request per listing page and none per job.

## The kit

`rtk-source-kit` has what every source needs: `Http`/`Budget`,
`description_lines`, `is_us`, `workplace`, `salary_text`, `posted_text`,
`parse_iso`/`parse_epoch`. If the site's listing already has each description
(most JSON APIs), subclass `rtk_source_kit.FeedSource`: it brings the pacing
floors (`min_delay`, `min_cache_hours`), the shared filters (`keep()`), the job
dict (`job()`) and a details() that needs no request. A whole source is then a
field mapping in `pages()`:

```python
from rtk_core.api import Page
from rtk_source_kit import FeedSource, parse_iso

class MyBoard(FeedSource):
    name, description = "myboard", "My Board remote jobs (public API)"
    terms = "Public API; link to the listing. https://myboard.example/api"
    min_delay, max_pages = 2.0, 1

    def pages(self, days, max_pages):
        jobs = []
        for r in self.get_json("https://myboard.example/api/jobs")["jobs"]:
            when = parse_iso(r["posted"])
            j = self.job(r["id"], r["title"], r["company"], r["url"], r["location"], when, html=r["body"])
            if self.keep(j, when, r.get("tags", [])):
                jobs.append(j)
        yield Page(1, 1, jobs)
```

## Testing

Tests never touch the network or the user's files. Replace the HTTP client with a
fake that returns made-up data, and call the shared contract check:

```python
from rtk_core.testing import check_source, sandbox

def test_contract(tmp_path):
    src = MyBoard(sandbox(tmp_path), {})
    src._http = FakeHttp()
    jobs = check_source(src)          # fields, IDs, pages, details, terms, handles
    assert [j["id"] for j in jobs] == ["myboard:1"]
```

Then test the board-specific parts: field mapping, the filters you handle, the
pacing floors. Use made-up companies and text, never a copied posting.

Try it for real on a handful of jobs, saving nothing:

```
scripts/jobwatch.sh --sources myboard --max-jobs 5 --dry-run --no-open
```

and read `user/jobs/dry-run.md`.

## Installing

- **Inside this repo:** a package under `packages/` with an entry point in its
  `pyproject.toml`, added to the root `pyproject.toml`; then `uv sync`.
- **Outside it** (a private source, or one you're trying out): a folder with a
  `pyproject.toml` that has the same entry point, listed in `user/toolkit.toml`:

  ```toml
  [toolkit]
  plugin_dirs = ["~/Projects/rtk-source-myboard"]
  ```

  It shares the toolkit's environment, so it may only import what the toolkit
  installs. Run its tests from the toolkit repo:
  `uv run pytest ~/Projects/rtk-source-myboard/tests`.

Keep a source that's yours alone in **its own repo**, loaded with
`plugin_dirs`. Don't add it to a copy of this repo as a git submodule or
subtree: a submodule records the other repo's address in this one, and a subtree
copies its code and history in.

To keep its name out of your copy of this repo, list it in your private
`user/toolkit.toml`; the privacy test then fails if it shows up in any tracked file:

```toml
[privacy]
never_in_tracked = ["My Board", "myboard"]
```

Then add its name to a profile's `sources` and run `uv run toolkit check`.
`uv run toolkit plugins` lists it with its version and plugin API.

## Versioning

A source carries two version numbers (see [VERSIONING.md](../VERSIONING.md)):

- **`api`**, the plugin API it targets: `api = 1` today. The toolkit refuses to
  load a plugin whose API it doesn't support, with a message, instead of failing
  partway through a run. Additions to the API (a new optional method, a new job
  field, a new filter) don't change it; renaming or removing something, or
  changing what a method must return, does. When it changes, the old number stays
  supported for one release where practical.
- **Its own package version** in its `pyproject.toml`, with its own
  `CHANGELOG.md`. A source kept outside this repo is versioned independently of
  the toolkit. Bump it whenever the source changes, and note in its changelog
  which plugin API (and toolkit version) it was tested with.

When a source starts handling a new filter or changes the shape of its job IDs,
say so in its changelog. Changing ID shapes makes already-seen jobs look new.
