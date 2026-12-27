"""The results page: <home>/jobs/index.html plus one data file per day.

    [plugins.viewer]
    template = ""          # optional: path to your own page template (default: viewer.html here)

During a run the day's data file is rewritten after every listing page and
job (atomic rename) with a `live` block; the open page re-reads that local file
every few seconds. Only local files change; nothing is requested from any site.

It also writes data/applications.js: the application log's rows as they are now
(a read-only snapshot for the page's Applied view when the log isn't connected),
the paths of your CSV files, and the follow-up rules of [plugins.applied].
"""

import csv
import json
from pathlib import Path
from typing import Any

from rtk_core.api import Output
from rtk_core.util import write_atomic

TEMPLATE = Path(__file__).resolve().parent / "viewer.html"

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
                {k: r.get(k) for k in ("at", "days", "pages", "listed", "seconds", "new", "seen_before", "status")}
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
        write_atomic(
            data_dir / "index.js", f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.days = {json.dumps(days)};\n"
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
