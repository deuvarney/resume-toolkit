"""Tidy the application log (reference/applications.csv) without losing history.

Safe fixes (applied with --write): extra spaces, dates in other formats turned
into YYYY-MM-DD, one spelling per status (the one the file uses most), exact
duplicate rows dropped, and the optional `url` column added to the header.

Likely duplicates (same company and role, dates that agree or are blank) are
only reported unless merge=True: then they become one row, keeping the latest
status and filling blank cells from the others.

Rows that look garbled (letters and digits interleaved, as from a bad paste) are
reported, never changed: only you know what they should say.

Two optional columns, added by the results page's Applied page when you first set
one (never added here): `follow_up` (YYYY-MM-DD, other date formats are fixed like
`applied`) and `stages`, interview stages as `screen:2026-01-05; technical:2026-01-12:note`
(stage names: screen, technical, onsite, offer, other). Bad stage names or dates are
reported, never changed.
"""

import datetime as dt
import re
from collections import Counter
from dataclasses import dataclass, field

from .applied import company_norm, row_url

COLUMNS = ["company", "role", "salary", "applied", "updated", "status", "url"]
DATE_COLUMNS = ("applied", "updated")
OPTIONAL_COLUMNS = ("follow_up", "stages")  # the results page adds them; kept when present, never added
STAGES = ("screen", "technical", "onsite", "offer", "other")
STAGE_RX = re.compile(r"^([A-Za-z]+):([^:]*)(?::(.*))?$")
DATE_FORMATS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%Y/%m/%d",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d-%b-%Y",
    "%Y-%m-%dT%H:%M:%S",
]


@dataclass
class Result:
    rows: list[dict[str, str]]
    columns: list[str]
    fixes: list[str] = field(default_factory=list)  # applied by write()
    likely: list[str] = field(default_factory=list)  # likely duplicates (merged only with merge=True)
    warnings: list[str] = field(default_factory=list)  # for a person to look at

    @property
    def changed(self):
        return bool(self.fixes)


def clean(s):
    return " ".join((s or "").split())


def iso_date(s):
    """YYYY-MM-DD for a date in a known format; None if it isn't one."""
    s = clean(s)
    for f in DATE_FORMATS:
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    return None


def looks_garbled(text):
    """Letters with single digits or $ between them, three times or more: "S$o1ft7w5a"."""
    return len(re.findall(r"(?=[A-Za-z][\d$][A-Za-z])", text or "")) >= 3


def stage_problems(text):
    """What's wrong with a `stages` cell ("screen:2026-01-05; technical:2026-01-12:note")."""
    out = []
    for entry in (x.strip() for x in (text or "").split(";")):
        if not entry:
            continue
        m = STAGE_RX.match(entry)
        if not m:
            out.append(f"{entry!r} isn't stage:YYYY-MM-DD")
            continue
        name, date = m.group(1).lower(), m.group(2).strip()
        if name not in STAGES:
            out.append(f"{entry!r}: unknown stage {m.group(1)!r} (use {', '.join(STAGES)})")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", date) or iso_date(date) is None:
            out.append(f"{entry!r}: {date!r} isn't a YYYY-MM-DD date")
    return out


def role_key(role):
    return " ".join(re.findall(r"[a-z0-9]+", (role or "").lower()))


def _label(i, row):
    return f"line {i}: {row.get('company', '')} · {row.get('role', '')}"


def tidy(rows, columns, merge=False):
    """rows: dicts as csv.DictReader gives them (line numbers start at 2)."""
    cols = list(columns or [])
    out = Result(rows=[], columns=cols)
    for c in COLUMNS:
        if c not in cols:
            cols.append(c)
            if c == "url":
                out.fixes.append("header: added the optional `url` column (the posting's link)")
            else:
                out.warnings.append(f"header: `{c}` was missing; added it empty")

    # 1. spaces and dates, cell by cell
    work = []
    for i, raw in enumerate(rows, start=2):
        row = {c: raw.get(c) or "" for c in cols}
        if not row["url"] and row_url(raw):  # a link past the end of an old header
            row["url"] = row_url(raw)
            out.fixes.append(f"{_label(i, row)}: link past the last column moved into `url`")
        extra = [x for x in (raw.get(None) or []) if x and x.strip() and x.strip() != row["url"]]
        if extra:
            out.warnings.append(f"{_label(i, row)}: {len(extra)} extra value(s) past the last column: {extra}")
        for c in cols:
            v = clean(row[c])
            if v != row[c]:
                out.fixes.append(f"{_label(i, row)}: extra spaces in `{c}`")
                row[c] = v
        for c in DATE_COLUMNS + (("follow_up",) if "follow_up" in cols else ()):
            if row[c] and not re.fullmatch(r"\d{4}-\d\d-\d\d", row[c]):
                d = iso_date(row[c])
                if d:
                    out.fixes.append(f"{_label(i, row)}: `{c}` {row[c]!r} → {d}")
                    row[c] = d
                else:
                    out.warnings.append(f"{_label(i, row)}: `{c}` {row[c]!r} isn't a date")
        if "stages" in cols and row["stages"]:
            out.warnings.extend(f"{_label(i, row)}: `stages` {x}" for x in stage_problems(row["stages"]))
        if looks_garbled(row["role"]) or looks_garbled(row["company"]):
            out.warnings.append(f"{_label(i, row)}: looks garbled (letters and digits interleaved); left as is")
        work.append((i, row))

    # 2. one spelling per status: the most common one in the file
    spellings: dict[str, Counter] = {}
    for _, row in work:
        if row["status"]:
            spellings.setdefault(row["status"].lower(), Counter())[row["status"]] += 1
    best = {k: c.most_common(1)[0][0] for k, c in spellings.items()}
    for i, row in work:
        want = best.get(row["status"].lower())
        if want and want != row["status"]:
            out.fixes.append(f"{_label(i, row)}: status {row['status']!r} → {want!r}")
            row["status"] = want

    # 3. exact duplicates (ignoring case)
    seen: dict[tuple, int] = {}
    kept = []
    for i, row in work:
        key = tuple(row[c].lower() for c in cols)
        if key in seen:
            out.fixes.append(f"{_label(i, row)}: exact duplicate of line {seen[key]}, dropped")
            continue
        seen[key] = i
        kept.append((i, row))

    # 4. likely duplicates: same company + role, dates that don't disagree
    groups: dict[tuple, list] = {}
    for i, row in kept:
        groups.setdefault((company_norm(row["company"]), role_key(row["role"])), []).append((i, row))
    drop = set()
    for (co, role), members in groups.items():
        if not co or not role or len(members) < 2:
            continue
        dates = {r["applied"] for _, r in members if r["applied"]}
        if len(dates) > 1:
            continue  # applied on different days: a real re-application
        lines = ", ".join(str(i) for i, _ in members)
        latest = max(members, key=lambda m: (m[1]["updated"] or m[1]["applied"], m[0]))
        out.likely.append(
            f"lines {lines}: {members[0][1]['company']} · {members[0][1]['role']} (keeps line {latest[0]}'s status)"
        )
        if merge:
            target = latest[1]
            for _, r in members:
                for c in cols:
                    if not target[c] and r[c]:
                        target[c] = r[c]
            drop |= {i for i, r in members if r is not target}
    out.rows = [row for i, row in kept if i not in drop]
    if merge and drop:
        out.fixes.extend(f"merged likely duplicates, {x}" for x in out.likely)
    out.columns = cols
    return out
