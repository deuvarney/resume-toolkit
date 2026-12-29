"""Past applications: an "Applied" chip on a job's card and points off.

[plugins.applied]
table = "reference/applications.csv"   # company,role,salary,applied,updated,status[,url]
dirs = ["~/Documents/Applications"]     # folders of past applications (optional)
file_prefix = ""                        # <prefix>Resume_<Company> files count too
profile = "reference/applicant-profile.toml"  # [work] current_employer, if not set here
applied_before_penalty = 10
applied_before_months = 0                # only applications this recent count (0 = any age)
...                                     # staleness labels: see examples/user/toolkit.toml
"""

import contextlib
import csv
import datetime as dt
import re
import tomllib
from pathlib import Path
from typing import Any

from rtk_core.api import Scorer
from rtk_core.util import norm_url


def row_url(row):
    """A row's posting URL: the `url` column, or (in a file whose header predates
    that column) an extra trailing value that is a link."""
    url = (row.get("url") or "").strip()
    if not url:
        extra = [x.strip() for x in (row.get(None) or []) if x and x.strip().startswith(("https://", "http://"))]
        url = extra[0] if extra else ""
    return url


def company_norm(name):
    n = re.sub(r"\.(pdf|docx?|txt)$", "", name.lower())
    n = re.sub(r"[^a-z0-9]+", " ", n)
    n = re.sub(r"\b(the|inc|llc|ltd|corp|corporation|co|company)\b", " ", n)
    return " ".join(n.split())


class Applied(Scorer):
    settings_help = {
        "applied_before_penalty": "Points taken off a job at a company you already applied to, according to your application log. Set 0 to keep the chip without changing the score.",
        "applied_before_months": "Only applications from the last this many months count against a job. 0 counts every application, however old.",
        "stale_pending_days": "An application still 'Pending' after this many days is labeled as not followed up.",
        "stale_interview_days": "An application marked interviewing with no change for this many days is treated as ended.",
        "min_name_length": "Company names shorter than this must match exactly, so a short name is not matched inside a longer one.",
        "table": "Path to your application log (a CSV). It is read to mark companies you applied to and fill the Applications page.",
        "dirs": "Extra folders of tailored documents. A company with a folder there also counts as applied to.",
        "file_prefix": "The prefix on your document file names, used to tell which company a document belongs to.",
        "ignore": "Folder or company names to leave out when working out where you have applied.",
        "profile": "Path to your applicant profile; your current employer there gets its own chip.",
        "stale_pending_statuses": "The statuses in your log that count as still waiting for a reply.",
        "stale_pending_label": "The words shown for an application that was never followed up.",
        "stale_interview_label": "The words shown for interviews that seem to have ended without an update.",
    }
    name = "applied"
    description = '"Applied" chip from your application log and folders, and points off for a past application'
    settings_schema = {
        "applied_before_penalty": {"type": "int", "min": 0, "max": 100, "label": "Points off for a past application"},
        "applied_before_months": {
            "type": "int",
            "min": 0,
            "max": 120,
            "label": "Only applications this recent count (months, 0 = any age)",
        },
        "stale_pending_days": {"type": "int", "min": 1, "label": "Pending counts as not followed up after (days)"},
        "stale_interview_days": {"type": "int", "min": 1, "label": "Interviewing counts as ended after (days)"},
        "min_name_length": {"type": "int", "min": 1, "advanced": True},
    }
    defaults = {
        "table": "reference/applications.csv",
        "dirs": [],
        "file_prefix": "",
        "ignore": [],
        "profile": "reference/applicant-profile.toml",
        "min_name_length": 5,
        "stale_pending_days": 30,
        "stale_pending_statuses": ["Pending"],
        "stale_pending_label": "Not followed up",
        "stale_interview_days": 28,
        "stale_interview_label": "Interviews ended",
        "applied_before_penalty": 10,
        # only applications this recent count against a job (0 = any age)
        "applied_before_months": 0,
    }

    def setup(self):
        s = self.settings
        if "current_employer" not in s and self.ctx:  # the name is private: read it from the profile
            prof = self.ctx.paths.resolve(s["profile"])
            if prof.exists():
                s["current_employer"] = tomllib.loads(prof.read_text()).get("work", {}).get("current_employer", "")
        self._cache = None
        self._urls: set[str] = set()

    # ------------------------------------------------------------- loading
    def _resolve(self, p):
        return self.ctx.paths.resolve(p) if self.ctx else Path(p).expanduser()

    def files(self):
        """Files/folders whose change means reloading (the live page refreshes often)."""
        s = self.settings
        out = [self._resolve(s["table"])] if s.get("table") else []
        for d in s.get("dirs", []):
            base = self._resolve(d)
            out.append(base)
            if base.is_dir():
                out += [p for p in base.iterdir() if p.is_dir()]
        return out

    def load(self):
        """{normalized company: {"name", "when": date, "apps": [{role, date, status}]}}.
        Also sets self._urls: the posting URLs in the table's optional `url` column."""
        s = self.settings
        found: dict[str, dict[str, Any]] = {}
        ignore = {company_norm(x) for x in s.get("ignore", [])}

        def entry(name):
            key = company_norm(name)
            if not key or key in ignore:
                return None
            return found.setdefault(key, {"name": name.strip(), "when": None, "apps": []})

        def seen_on(e, when):
            if when and (e["when"] is None or when > e["when"]):
                e["when"] = when

        self._urls = set()
        tpath = self._resolve(s["table"]) if s.get("table") else None
        if tpath and tpath.exists():
            with tpath.open(newline="", encoding="utf-8-sig") as f:  # Excel's "CSV UTF-8" adds a BOM (#82)
                for row in csv.DictReader(f):
                    if row_url(row):
                        self._urls.add(norm_url(row_url(row)))
                    for part in re.split(r"\s*[|/]\s*", row.get("company", "")):
                        e = entry(part)
                        if not e:
                            continue
                        when = None
                        with contextlib.suppress(ValueError):  # undated or malformed: stays None
                            when = dt.date.fromisoformat(row.get("applied") or "")
                        seen_on(e, when)
                        e["apps"].append({"role": row.get("role", ""), "date": when, "status": row.get("status", "")})

        def add_folder(name, path):
            files = [
                q for q in ([path] if path.is_file() else path.rglob("*")) if q.is_file() and not q.name.startswith(".")
            ]
            if not files:
                return
            when = dt.date.fromtimestamp(max(q.stat().st_mtime for q in files))
            for part in re.split(r"\s*\|\s*", name):
                e = entry(part)
                if e:
                    seen_on(e, when)

        prefix_rx = re.escape(s.get("file_prefix", "")) + r"Resume\s*[-_]\s*(.+?)\.\w+$"
        for d in s.get("dirs", []):
            base = self._resolve(d)
            if not base.is_dir():
                continue
            for item in base.iterdir():
                if item.name.startswith("."):
                    continue
                if item.is_dir() and re.fullmatch(r"20\d\d", item.name):
                    for sub in item.iterdir():  # e.g. Resumes/2026/<Company>
                        if sub.is_dir():
                            add_folder(sub.name, sub)
                elif item.is_dir():
                    add_folder(item.name, item)
                else:
                    m = re.match(prefix_rx, item.name)
                    if m:
                        add_folder(m.group(1), item)
        return found

    def applied(self):
        sig = tuple((str(p), p.stat().st_mtime_ns if p.exists() else None) for p in self.files())
        if self._cache is None or self._cache[0] != sig:
            self._cache = (sig, self.load())
        return self._cache[1]

    # ------------------------------------------------------------- matching
    def match(self, company, applied=None):
        s = self.settings
        applied = self.applied() if applied is None else applied
        c = company_norm(company)
        if not c:
            return None
        minlen = s.get("min_name_length", 5)
        for key, e in applied.items():
            if key == c or (
                len(key) >= minlen
                and len(c) >= minlen
                and (re.search(rf"\b{re.escape(key)}\b", c) or re.search(rf"\b{re.escape(c)}\b", key))
            ):

                def shown(a):  # statuses that mean nothing more is coming, after a while
                    age = (dt.date.today() - a["date"]).days if a["date"] else None
                    if a["status"] in s.get("stale_pending_statuses", ["Pending"]) and (
                        age is None or age > s.get("stale_pending_days", 30)
                    ):
                        return s.get("stale_pending_label", "Not followed up")
                    if a["status"] in ("Interviewing", "Interview request") and (
                        age is None or age > s.get("stale_interview_days", 28)
                    ):
                        return s.get("stale_interview_label", "Interviews ended")
                    return a["status"]

                apps = [dict(a, status=shown(a)) for a in e["apps"]]
                apps.sort(key=lambda a: a["date"] or dt.date.min, reverse=True)
                latest = apps[0] if apps else {}
                current = company_norm(s.get("current_employer", "")) == key
                return {
                    "current": current,
                    "name": e["name"],
                    "when": e["when"].strftime("%b %Y") if e["when"] else "",
                    "last": e["when"].isoformat() if e["when"] else "",
                    "status": latest.get("status", ""),
                    "role": latest.get("role", ""),
                    "count": len(apps),
                    "history": [
                        f"{a['date'].strftime('%b %Y') if a['date'] else 'undated'} · {a['role']} · "
                        f"{a['status'] or 'no status'}"
                        for a in apps
                    ],
                }
        return None

    # -------------------------------------------------------------- plugin
    def annotate(self, view, job):
        view["applied"] = self.match(job.get("company", ""))
        if view["applied"] is not None:
            # this very posting is in the log (by its URL), not just the company: tracking
            # parameters, "www." and trailing slashes don't count, and the same job found
            # by another source ("Also on", linked before scoring) counts too (#20)
            urls = [job.get("url"), view.get("url"), job.get("apply_url")]
            urls += [a.get("url") for a in view.get("also_on") or []]
            view["applied"]["this_job"] = any(norm_url(u) in self._urls for u in urls if norm_url(u))

    def score(self, view, job):
        a = view.get("applied")
        if a and not a.get("current"):
            s = self.settings
            months, status = s["applied_before_months"], f", {a['status']}" if a["status"] else ""
            if months and a.get("last"):
                age = (dt.date.today() - dt.date.fromisoformat(a["last"])).days
                if age > months * 365.25 / 12:
                    return 0, [f"+0 applied before ({a['when']}{status}; over {months} months ago)"]
            p = s["applied_before_penalty"]
            return -p, [f"−{p} applied before ({a['when']}{status})"]
        return 0, []
