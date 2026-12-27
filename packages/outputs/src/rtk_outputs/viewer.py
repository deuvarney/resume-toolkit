"""The results page: <home>/jobs/index.html plus one data file per day.

    [plugins.viewer]
    template = ""          # optional: path to your own page template (default: viewer.html here)

During a run the day's data file is rewritten after every listing page and
job (atomic rename) with a `live` block; the open page re-reads that local file
every few seconds. Only local files change; nothing is requested from any site.

It also writes data/applications.js: the application log's rows as they are now
(a read-only snapshot for the page's Applied view when the log isn't connected),
the paths of your CSV files, and the follow-up rules of [plugins.applied].

Every card carries `posted_at` and `found_at` (local "YYYY-MM-DDTHH:MM:SS"). The page
can group days by posting date: `data/dates.json` (mirrored as `JOBWATCH.posted` in
`data/index.js`) records which posting days each found day holds, for the Day menu.
"""

import csv
import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from rtk_core.api import Output
from rtk_core.util import write_atomic

TEMPLATE = Path(__file__).resolve().parent / "viewer.html"
# A job is filed under its posting day only within this many days before the day it
# was found (the longest listing window); older or odd dates stay on the found day.
POSTED_LOOKBACK_DAYS = 7
DAY_RX = re.compile(r"\d{4}-\d{2}-\d{2}")


def post_day(view, found_day):
    """The day a card is filed under when grouping by posting date (the page does the same)."""
    pa = (view.get("posted_at") or "")[:10]
    if not DAY_RX.fullmatch(pa) or not DAY_RX.fullmatch(found_day):
        return found_day
    found = dt.date.fromisoformat(found_day)
    posted = dt.date.fromisoformat(pa)
    if posted > found or (found - posted).days > POSTED_LOOKBACK_DAYS:
        return found_day
    return pa


# What the page needs from [plugins.applied] and [plugins.company_signals] (their defaults)
APPLIED = {
    "table": "reference/applications.csv",
    "stale_pending_days": 30,
    "stale_pending_statuses": ["Pending"],
    "stale_pending_label": "Not followed up",
    "stale_interview_days": 28,
    "stale_interview_label": "Interviews ended",
}
SIGNALS = {"ratings_file": "reference/company-ratings.csv", "layoffs_dir": "reference/layoffs"}
LOG_COLUMNS = ["company", "role", "salary", "applied", "updated", "status", "url"]


def _shown(home, path):
    """A configured path as the page shows it: relative to the home folder when inside it."""
    try:
        return path.relative_to(home).as_posix()
    except ValueError:
        return str(path)


def application_log(ctx):
    """{"rows", "header", "exists", "files", "rules", "generated"} for data/applications.js."""
    cfg = ctx.config
    ap = {**APPLIED, **(cfg.plugin_settings("applied") if cfg else {})}
    sig = {**SIGNALS, **(cfg.plugin_settings("company_signals") if cfg else {})}
    home = ctx.paths.home
    table = ctx.paths.resolve(ap["table"]) if ap.get("table") else None
    rows, header = [], []
    if table and table.exists():
        with table.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, [])
            names = [h.strip() for h in header]
            for n, values in enumerate(reader, 1):
                if not any(v.strip() for v in values):
                    continue
                row: dict[str, Any] = {k: "" for k in LOG_COLUMNS}
                row.update({k: v for k, v in zip(names, values, strict=False) if k})
                # an older file without a url column may carry the link as an extra value
                extra = [v.strip() for v in values[len(names) :] if v.strip().startswith(("https://", "http://"))]
                if not row.get("url") and extra:
                    row["url"] = extra[0]
                row["_n"] = n  # record number after the header
                rows.append(row)
    return {
        "rows": rows,
        "header": [h.strip() for h in header],
        "exists": bool(table and table.exists()),
        "files": {
            "applications": _shown(home, table) if table else "",
            "rating": _shown(home, ctx.paths.resolve(sig["ratings_file"])),
            "layoff": _shown(home, ctx.paths.resolve(sig["layoffs_dir"]) / "manual.csv"),
        },
        "rules": {k: ap[k] for k in APPLIED if k != "table"},
        "generated": ctx.today.isoformat(),
    }


class Viewer(Output):
    name = "viewer"
    description = "Results page with filters, live progress during a run, day picker"
    defaults = {"template": ""}

    def setup(self):
        t = self.settings.get("template")
        self.template = self.ctx.paths.resolve(t) if t and self.ctx else TEMPLATE

    def publish(self, label, day, state, views, live):
        out = self.ctx.paths.jobs
        data_dir = out / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        runs = state["runs"]
        data = {
            "day": day,
            "jobs": views,
            "runs": [
                {
                    k: r.get(k)
                    for k in ("at", "days", "pages", "listed", "seconds", "new", "seen_before", "status", "retry")
                }
                for r in runs
            ],
            "errors": [e for r in runs for e in r["errors"]],
            "live": live,
        }
        write_atomic(
            data_dir / f"{label}.js",
            "window.JOBWATCH = window.JOBWATCH || {};\n"
            f"JOBWATCH[{json.dumps(label)}] = {json.dumps(data, ensure_ascii=False)};\n",
        )
        days = sorted(p.stem for p in data_dir.glob("????-??-??.js"))
        posted = self.posted_index(data_dir, label, views, days)
        write_atomic(
            data_dir / "index.js",
            f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.days = {json.dumps(days)};\n"
            f"JOBWATCH.posted = {json.dumps(posted, sort_keys=True)};\n",
        )
        log = application_log(self.ctx)
        write_atomic(
            data_dir / "applications.js",
            "window.JOBWATCH = window.JOBWATCH || {};\n"
            f"JOBWATCH.applications = {json.dumps(log, ensure_ascii=False)};\n",
        )
        viewer = out / "index.html"
        template = self.template.read_text()
        if not viewer.exists() or viewer.read_text() != template:
            write_atomic(viewer, template)
        return f"{viewer.as_uri()}#{label}"

    def posted_index(self, data_dir, label, views, days):
        """{found day: {posting day: cards}} for the Day menu's "group by posting date",
        kept in data/dates.json (days published before it existed are simply absent;
        `--rebuild DAY` adds one)."""
        path = data_dir / "dates.json"
        try:
            index = json.loads(path.read_text()) if path.exists() else {}
        except ValueError:
            index = {}
        if DAY_RX.fullmatch(label):
            counts = Counter(post_day(v, label) for v in views if v.get("status") in ("match", "less"))
            index[label] = dict(sorted(counts.items()))
        index = {d: v for d, v in index.items() if d in days}
        write_atomic(path, json.dumps(index, indent=1, sort_keys=True) + "\n")
        return index
