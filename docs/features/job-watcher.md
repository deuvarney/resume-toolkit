# Job watcher

Finds remote jobs from the sources you pick, checks each one against your rules, scores it and writes a results
page. It only reads: it never applies to anything.

## Run it

```
scripts/jobwatch.sh                          # the default profile; opens the page, which fills in live
scripts/jobwatch.sh --profile feeds          # another profile
scripts/jobwatch.sh --dry-run --max-pages 3  # try settings: saves nothing, writes jobs/dry-run.md
scripts/jobwatch.sh --rebuild                # redraw today's page from saved results, with no requests
```

`--help` lists the rest (`--days`, `--sources`, `--max-jobs`, `--no-open`). With the server, or in the demo, the
**▶ Run…** button on the results page does the same.

## What it does with the results

- Several runs a day add to one page. A job listed on an earlier day is not listed again.
- A job page that fails to load is retried first on the next run.
- Ctrl-C keeps what was already checked. Only one run happens at a time.

## Sources and settings

A **profile** in `toolkit.toml` names the sources, checks, scorers and outputs of a run. Sources include company
job boards on Greenhouse, Ashby and Lever (list yours in `[plugins.boards]`) and the public feeds of Remotive,
Remote OK, Himalayas and Jobicy. Every source keeps a minimum pause between requests and a request cap, and each
site's terms apply to you. To add your own source, see [writing a source](../writing-a-source.md).

## Limits

The search assumes a US-based worker (#25). Nothing is scheduled: you start every run.

---
[How to test it](../testing/job-watcher.md) · [All features](../using-the-pages.md)
