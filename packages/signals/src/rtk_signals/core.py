"""Company signals for the job watcher: employee ratings and layoff notices.

Reads local files only; nothing here fetches anything. Review sites (Glassdoor,
Indeed, Blind, ...) forbid automated access, so ratings are saved by hand (by you,
or by Claude on request from a normal web search), and layoff data comes from CSV
exports you download from a source whose terms allow it.

  reference/company-ratings.csv   company,source,rating,reviews,checked,url,notes
                                  (one row per company + source; newest `checked` wins)
  reference/layoffs/*.csv         any layoff / WARN export; columns are detected
                                  (company, date, workers), or set per file in
                                  [plugins.company_signals.layoff_files] of user/toolkit.toml

Both live under reference/, which git ignores.

Paths in the settings are relative to the private home folder (user/). The
plugin is in __init__.py; the command line (uv run company-signals) in cli.py.
"""

import csv
import datetime as dt
import re
from pathlib import Path
from typing import Any

# Words that may follow a company's name without making it a different company:
# "Amazon.com Services LLC" is Amazon, "Apple Leisure Group" is not Apple.
GENERIC = {
    "com",
    "services",
    "service",
    "technologies",
    "technology",
    "tech",
    "holdings",
    "holding",
    "us",
    "usa",
    "america",
    "americas",
    "north",
    "global",
    "international",
    "intl",
    "labs",
    "lab",
    "software",
    "systems",
    "solutions",
    "operations",
    "enterprises",
    "hq",
    "ai",
    "io",
    "app",
    "apps",
    "digital",
    "online",
    "platforms",
    "platform",
    "plc",
    "lp",
    "pbc",
}

COMPANY_COLS = ["company", "company_name", "employer", "employer_name", "business_name", "organization", "name"]
DATE_COLS = [
    "notice_date",
    "date_received",
    "received_date",
    "warn_date",
    "date",
    "layoff_date",
    "date_added",
    "effective_date",
    "announced",
]
COUNT_COLS = [
    "employees",
    "employees_affected",
    "number_of_workers",
    "workers",
    "workers_affected",
    "number_affected",
    "affected",
    "jobs",
    "laid_off",
    "laid_off_count",
    "total_laid_off",
    "num_employees",
    "headcount",
]
WHERE_COLS = ["state", "location", "city", "location_hq", "county"]
DATE_FORMATS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%Y/%m/%d",
    "%b %d, %Y",
    "%B %d, %Y",
    "%b %d %Y",
    "%B %d %Y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%m-%d-%Y",
    "%b %Y",
    "%B %Y",
]


def norm(name):
    """Lowercase, punctuation and legal suffixes dropped: 'The Acme Co., Inc.' -> 'acme'."""
    n = (name or "").lower().replace("&", " and ")
    n = re.sub(r"[^a-z0-9]+", " ", n)
    n = re.sub(r"\b(the|inc|incorporated|llc|ltd|limited|corp|corporation|co|company)\b", " ", n)
    return " ".join(n.split())


def same_company(a, b):
    """a, b normalized. Equal, or one is the other plus only GENERIC words."""
    if not a or not b:
        return False
    if a == b:
        return True
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    if not long_.startswith(short + " "):
        return False
    return all(w in GENERIC for w in long_[len(short) :].split())


class Index:
    """Rows by normalized company, bucketed by first word so a lookup only
    compares against companies that could match."""

    def __init__(self):
        self.by_first = {}

    def add(self, name, row):
        key = norm(name)
        if key:
            self.by_first.setdefault(key.split()[0], []).append((key, row))

    def find(self, company):
        key = norm(company)
        if not key:
            return []
        return [row for k, row in self.by_first.get(key.split()[0], []) if same_company(key, k)]

    def __len__(self):
        return sum(len(v) for v in self.by_first.values())


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    if re.match(r"\d{4}-\d\d-\d\d", s):
        s = s[:10]
    for f in DATE_FORMATS:
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def parse_int(s):
    digits = re.sub(r"[^\d]", "", str(s or ""))
    return int(digits) if digits else None


def _header_key(h):
    return re.sub(r"[^a-z0-9]+", "_", (h or "").strip().lower()).strip("_")


def _pick(headers, wanted, override=None):
    """The real header name for the first wanted column present."""
    keyed = {_header_key(h): h for h in headers}
    if override:
        return keyed.get(_header_key(override))
    return next((keyed[w] for w in wanted if w in keyed), None)


def _path(p, home=None):
    """Settings paths: absolute or ~ as given, otherwise relative to the home folder
    (cfg["_home"], set by the plugin and the CLI)."""
    p = Path(p).expanduser()
    return p if p.is_absolute() or home is None else Path(home) / p


def load_ratings(cfg):
    """Index of rating rows from the ratings CSV (missing file = no ratings)."""
    idx, path = Index(), _path(cfg.get("ratings_file", "reference/company-ratings.csv"), cfg.get("_home"))
    if not path.exists():
        return idx
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            rating = row.get("rating", "").strip()
            try:
                rating = float(rating)
            except ValueError:
                continue  # a row without a number (e.g. "not found") is a note, not a rating
            idx.add(
                row.get("company", ""),
                {
                    "source": (row.get("source") or "").strip() or "unknown source",
                    "rating": rating,
                    "reviews": parse_int(row.get("reviews")),
                    "checked": parse_date(row.get("checked")),
                    "url": (row.get("url") or "").strip(),
                    "notes": (row.get("notes") or "").strip(),
                },
            )
    return idx


def load_checks(cfg):
    """Index of every lookup in the ratings CSV, found or not: {"checked", "found"}.
    A 'not found' row is a lookup too, so it isn't repeated until it expires."""
    idx, path = Index(), _path(cfg.get("ratings_file", "reference/company-ratings.csv"), cfg.get("_home"))
    if path.exists():
        with path.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                try:
                    float(row.get("rating", ""))
                    found = True
                except ValueError:
                    found = False
                idx.add(row.get("company", ""), {"checked": parse_date(row.get("checked")), "found": found})
    return idx


def due_for_lookup(companies, signals, cfg, today=None):
    """Companies whose rating should be looked up (again), grouped:
    never: no lookup on file; stale: every rating is past stale_after_days;
    recheck: only 'not found' lookups, all past stale_after_days."""
    today = today or dt.date.today()
    limit = cfg.get("stale_after_days", 90)
    checks = load_checks(cfg)

    def fresh(c):
        return c["checked"] and (today - c["checked"]).days <= limit

    groups: dict[str, list[str]] = {"never": [], "stale": [], "recheck": []}
    for company in companies:
        rows = checks.find(company)
        if not rows:
            groups["never"].append(company)
        elif any(fresh(r) for r in rows):
            continue  # looked up recently, found or not
        elif any(r["found"] for r in rows):
            groups["stale"].append(company)
        else:
            groups["recheck"].append(company)
    return groups


def layoff_files(cfg):
    d = _path(cfg.get("layoffs_dir", "reference/layoffs"), cfg.get("_home"))
    return sorted(d.glob("*.csv")) if d.is_dir() else []


def load_layoffs(cfg, report=None):
    """Index of layoff events from every CSV in layoffs_dir. `report`, if a list,
    gets one line per file saying what was read."""
    idx = Index()
    overrides = cfg.get("layoff_files", {})
    for path in layoff_files(cfg):
        o = overrides.get(path.name, {})
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            col = {
                "company": _pick(headers, COMPANY_COLS, o.get("company")),
                "date": _pick(headers, DATE_COLS, o.get("date")),
                "count": _pick(headers, COUNT_COLS, o.get("count")),
                "where": _pick(headers, WHERE_COLS, o.get("where")),
            }
            source = o.get("source") or path.stem
            if not col["company"] or not col["date"]:
                if report is not None:
                    report.append(
                        f"{path.name}: SKIPPED, no company/date column found in {headers[:12]} "
                        f'(set them in [company_signals.layoff_files."{path.name}"])'
                    )
                continue
            rows = bad = 0
            for row in reader:
                when = parse_date(row.get(col["date"]))
                if not when:
                    bad += 1
                    continue
                idx.add(
                    row.get(col["company"], ""),
                    {
                        "name": (row.get(col["company"]) or "").strip(),
                        "date": when,
                        "source": source,
                        "count": parse_int(row.get(col["count"])) if col["count"] else None,
                        "where": (row.get(col["where"]) or "").strip() if col["where"] else "",
                    },
                )
                rows += 1
        if report is not None:
            report.append(
                f'{path.name}: {rows} rows as "{source}" (company={col["company"]!r}, '
                f"date={col['date']!r}, workers={col['count']!r}, where={col['where']!r})"
                + (f"; {bad} rows with an unreadable date skipped" if bad else "")
            )
    return idx


def load(cfg):
    return {"ratings": load_ratings(cfg), "layoffs": load_layoffs(cfg)}


def summarize(company, signals, cfg, today=None):
    """What the page shows for one company: {"ratings": [...], "layoffs": {...} | None}."""
    today = today or dt.date.today()
    stale_days = cfg.get("stale_after_days", 90)
    low = cfg.get("low_rating", 3.5)
    latest: dict[str, dict[str, Any]] = {}
    for r in signals["ratings"].find(company):
        prev = latest.get(r["source"].lower())
        if not prev or (r["checked"] or dt.date.min) > (prev["checked"] or dt.date.min):
            latest[r["source"].lower()] = r
    ratings = []
    for r in sorted(latest.values(), key=lambda r: -(r["reviews"] or 0)):
        age = (today - r["checked"]).days if r["checked"] else None
        ratings.append(
            {
                "source": r["source"],
                "rating": r["rating"],
                "reviews": r["reviews"],
                "checked": r["checked"].strftime("%b %Y") if r["checked"] else "",
                "stale": age is None or age > stale_days,
                "low": r["rating"] < low,
                "url": r["url"] if r["url"].startswith("https://") else "",
                "notes": r["notes"],
            }
        )

    window = cfg.get("layoff_window_days", 365)
    events = [e for e in signals["layoffs"].find(company) if 0 <= (today - e["date"]).days <= window]
    events.sort(key=lambda e: e["date"], reverse=True)
    layoffs = None
    if events:
        workers = [e["count"] for e in events if e["count"]]
        layoffs = {
            "events": len(events),
            "workers": sum(workers) if workers else None,
            "latest": events[0]["date"].strftime("%b %Y"),
            "window_months": round(window / 30.4),
            "sources": sorted({e["source"] for e in events}),
            "names": sorted({e["name"] for e in events})[:5],
            "detail": [
                f"{e['date'].isoformat()} · {e['count'] or '?'} workers · {e['where'] or 'location n/a'}"
                f" · {e['source']} ({e['name']})"
                for e in events[:8]
            ],
        }
    return {"ratings": ratings, "layoffs": layoffs}


def score(summary, cfg):
    """(points, reason) from the best fresh rating with enough reviews, plus the
    layoff penalty. Points are 0 when nothing qualifies."""
    pts, why = 0.0, []
    usable = [r for r in summary["ratings"] if not r["stale"] and (r["reviews"] or 0) >= cfg.get("min_reviews", 25)]
    if usable:
        r = usable[0]  # most reviews
        cap = cfg.get("points_max", 8)
        p = max(-cap, min(cap, (r["rating"] - cfg.get("neutral_rating", 3.5)) * cfg.get("points_per_star", 4)))
        if round(p):
            pts += p
            why.append(f"{'+' if p > 0 else '−'}{abs(round(p))} {r['source']} rating {r['rating']}")
    pen = cfg.get("layoff_penalty", 0)
    if pen and summary["layoffs"]:
        pts -= pen
        why.append(f"−{pen} layoffs in the last {summary['layoffs']['window_months']} months")
    return pts, why
