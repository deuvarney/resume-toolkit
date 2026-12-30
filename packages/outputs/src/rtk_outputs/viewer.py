"""The results page: <home>/jobs/index.html plus one data file per day.

    [plugins.viewer]
    template = ""          # optional: path to your own page template (default: viewer.html here)

During a run the day's data file is rewritten after every listing page and
job (atomic rename) with a `live` block; the open page re-reads that local file
every few seconds. Only local files change; nothing is requested from any site.

It also writes data/applications.js: the application log's rows as they are now
(a read-only snapshot for the page's Applied view when the log isn't connected),
the paths of your CSV files, and the follow-up rules of [plugins.applied].

And data/forms.js: the application forms read with `uv run ats fetch`
(<jobs>/applications/<board>_<id8>/), so a card can link its questions and drafted
answers ("questions ready"); cards of the day being written carry `forms` themselves.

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

from .settings_data import settings_data, skills_index

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "viewer.html"
# written next to index.html on every publish: the preferences page and the script both pages share
PAGE_FILES = (
    "preferences.html",
    "shared.js",
    "shared.css",
    "terms.js",
    "controls.js",
    "toml.js",
    "profile-edit.js",
    "whats-new.js",
    "whats-new-shots.js",
    "releases.html",
)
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


RETRY_ATTEMPTS = 3  # the engine's page loads per job before it gives up (#3)


def error_jobs(state, jobs_dir):
    """The day's job pages that couldn't be read (#4), each with what happened since:
    "fixed" (read by a later run: `by` = its time, or the day it was read), "retrying"
    (on the retry list: `attempt` of 3), "gave_up", or "failed" (a dry run). Older day
    files have none of these records; their errors stay text only."""
    runs = {r.get("n"): r for r in state.get("runs", [])}
    read = {jid: j for b in ("matches", "rejected", "non_us") for jid, j in state.get(b, {}).items()}
    retry = load_json_file(jobs_dir / "retry.json") or {}
    retry = retry.get("jobs", retry) if isinstance(retry, dict) else {}  # {"jobs": {id: entry}} (#3)
    seen = (load_json_file(jobs_dir / "seen.json") or {}).get("ids", {})
    latest: dict[str, dict[str, Any]] = {}
    for r in state.get("runs", []):
        for rec in r.get("error_jobs") or []:
            latest[rec.get("job_id") or rec.get("url", "")] = rec  # a later failure replaces an earlier one
    out = []
    for rec in latest.values():
        item = {k: rec.get(k, "") for k in ("at", "job_id", "title", "company", "source", "url", "message", "text")}
        item["attempt"] = rec.get("attempt", 0)
        jid = rec.get("job_id", "")
        if jid in read:
            found = runs.get(read[jid].get("run"), {})
            item.update(status="fixed", by=found.get("at", ""))
        elif jid in retry and isinstance(retry[jid], dict):
            item.update(status="retrying", attempt=retry[jid].get("attempts", item["attempt"]))
        elif rec.get("kind") == "gave_up":
            item.update(status="gave_up")
        elif jid in seen:
            item.update(status="fixed", by="", day=seen[jid])  # read on another day
        else:
            item.update(status=rec.get("kind") or "failed")
        item["attempts_max"] = RETRY_ATTEMPTS
        out.append(item)
    return out


def load_json_file(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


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


def _norm_url(u):
    """A URL compared loosely: no scheme, www., query, fragment or trailing slash;
    an Ashby/Lever "/application" (apply) page counts as its posting."""
    u = (u or "").strip().lower()
    u = re.sub(r"^[a-z]+://", "", u).split("#")[0].split("?")[0]
    u = re.sub(r"^www\.", "", u).rstrip("/")
    return re.sub(r"/(application|apply)$", "", u)


def _tokens(*values):
    out: set[str] = set()
    for v in values:
        out.update(t for t in re.split(r"[/:?=&#]+", _norm_url(v) if "/" in (v or "") else (v or "").lower()) if t)
    return out


def application_forms(ctx):
    """Forms read with `uv run ats fetch`: one entry per <jobs>/applications/<board>_<id8>/
    folder, with paths relative to the jobs folder (where index.html is) for data/forms.js."""
    base = ctx.paths.jobs / "applications"
    forms = []
    for f in sorted(base.glob("*/form.json")) if base.is_dir() else []:
        try:
            form = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        folder = f.parent
        rel = folder.relative_to(ctx.paths.jobs).as_posix()
        questions, answers = folder / "questions.md", folder / "answers.md"
        forms.append(
            {
                "dir": rel,
                "url": form.get("url", ""),
                "platform": form.get("platform", ""),
                "board": form.get("board", ""),
                "id": str(form.get("id", "")),
                "title": form.get("title", ""),
                "questions": f"{rel}/questions.md" if questions.exists() else "",
                "answers": f"{rel}/answers.md" if answers.exists() else "",
                "count": len(form.get("questions") or []),
            }
        )
    return forms


def match_form(card, forms):
    """The fetched form for a card: the same posting/apply URL, or the form's job ID as
    one segment of the card's URLs or ID (a company-board card's ID embeds it)."""
    urls = {_norm_url(card.get("url")), _norm_url(card.get("apply_url"))} - {""}
    tokens = _tokens(card.get("url"), card.get("apply_url"), card.get("id"))
    for f in forms:
        if _norm_url(f["url"]) in urls or (len(f["id"]) >= 6 and f["id"].lower() in tokens):
            return f
    return None


class Viewer(Output):
    settings_help = {
        "template": "Path to your own results page template to use in place of the shipped one. Leave empty for the shipped page.",
    }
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
        forms = application_forms(self.ctx)
        for v in views:  # "questions ready" chips (#67); the page also matches older days itself
            f = match_form(v, forms) if forms else None
            if f:
                v["forms"] = {k: f[k] for k in ("dir", "questions", "answers", "count")}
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
            "error_jobs": error_jobs(state, out),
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
        write_atomic(
            data_dir / "forms.js",
            f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.forms = {json.dumps(forms, ensure_ascii=False)};\n",
        )
        skills = skills_index(data_dir / "skills.json", label, views, days)
        write_atomic(
            data_dir / "settings.js",
            "window.JOBWATCH = window.JOBWATCH || {};\n"
            f"JOBWATCH.settings = {json.dumps(settings_data(self.ctx, skills), ensure_ascii=False)};\n",
        )
        viewer = out / "index.html"
        template = self.template.read_text()
        if not viewer.exists() or viewer.read_text() != template:
            write_atomic(viewer, template)
        for name in PAGE_FILES:
            text, dest = (HERE / name).read_text(), out / name
            if not dest.exists() or dest.read_text() != text:
                write_atomic(dest, text)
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
