"""Building blocks for job sources (see docs/writing-a-source.md).

A source package imports what it needs from here, so it holds only the parts
specific to its site: the field mapping, the terms it follows, its pacing floors.

    Http, Budget       polite HTTP: honest user agent, request cap, pause, cache;
                       Budget on 429/503 or the cap (re-raise it as RateLimited)
    description_lines  posting HTML -> lines with "## " headings and "• " bullets
    is_us              a board's free-text location -> US or not
    workplace          a board's location / work type -> "Remote", "Hybrid", "In-Office", ""
    salary_text        numbers -> "120K-150K Annually" (what salary scoring reads)
    parse_iso, parse_epoch   timestamps -> aware datetimes (None when unreadable)
    FeedSource         a base for sources whose listing carries whole descriptions:
                       pacing floors, the shared filters applied to each job, the
                       description kept from the listing for details()
"""

import datetime as dt
import html
import json
import re
from typing import Any

from rtk_ats import Budget, Http
from rtk_core.api import Job, RateLimited, Source
from rtk_core.plugins import PluginError
from rtk_core.util import local_iso, posted_text
from rtk_eligibility.rules import CODES, STATES

__all__ = [
    "Budget",
    "FeedSource",
    "Http",
    "description_lines",
    "is_us",
    "parse_epoch",
    "parse_iso",
    "posted_text",
    "salary_text",
    "workplace",
]

US_WORDS = re.compile(
    r"(?i)\bUnited States\b|\bUSA?\b|\bU\.S\.|\bAmericas?\b|\bNorth America\b|"
    r"\bBay Area\b|\bNYC\b|\bNew York City\b|\bWashington,? D\.?C\.?|\bSilicon Valley\b|\bLos Angeles\b"
)
OTHER_COUNTRY = re.compile(
    r"(?i)\b(Canada|Mexico|Brazil|Argentina|Colombia|UK|United Kingdom|England|Ireland|"
    r"Germany|France|Spain|Portugal|Netherlands|Poland|Romania|India|Singapore|Japan|"
    r"Australia|Philippines|Israel|EMEA|APAC|LATAM|Europe)\b"
)
STATE_NAMES = re.compile(r"\b(" + "|".join(re.escape(s) for s in STATES) + r")\b")
STATE_CODE = re.compile(r",\s*(" + "|".join(sorted(CODES)) + r")\b")
WORLDWIDE = re.compile(r"(?i)\b(worldwide|anywhere|global(ly)?)\b")
# Non-US cities boards write with their own country or region code, where that code
# is also a US state code ("Berlin, DE", "Bangalore, IN", "Milan, MI", "Toronto, CA"):
# the city decides, before the code is read as a state (#84). A US city with the same
# name and its own state ("Paris, TX", "Ann Arbor, MI") is unaffected.
ABROAD_CITY_CODES = {
    "berlin": "DE",
    "munich": "DE|BY",
    "hamburg": "DE",
    "frankfurt": "DE|HE",
    "bangalore": "IN|KA",
    "bengaluru": "IN|KA",
    "hyderabad": "IN|TG|TS",
    "pune": "IN|MH",
    "mumbai": "IN|MH",
    "chennai": "IN|TN",
    "gurgaon": "IN|HR",
    "gurugram": "IN|HR",
    "noida": "IN",
    "delhi": "IN|DL",
    "milan": "IT|MI",
    "rome": "IT|RM",
    "paris": "FR",
    "toronto": "CA|ON",
    "vancouver": "CA|BC",
    "montreal": "CA|QC",
    "amsterdam": "NL",
    "madrid": "ES|MD",
    "barcelona": "ES",
    "lisbon": "PT",
    "warsaw": "PL",
    "krakow": "PL",
    "tel aviv": "IL",
    "sao paulo": "BR|SP",
    "são paulo": "BR|SP",
    "mexico city": "MX",
    "singapore": "SG",
    "sydney": "AU",
    "melbourne": "AU",
}
ABROAD_CITY = re.compile(
    r"(?i)\b(?:"
    + "|".join(rf"{re.escape(city)},\s*(?-i:(?:{codes}))\b" for city, codes in ABROAD_CITY_CODES.items())
    + r")"
)
# Latin / South / Central America: "Americas" there isn't the US unless the US is named too
LATAM = re.compile(r"(?i)\b(LATAM|Latin America|South America|Central America)\b")
US_NAMED = re.compile(r"(?i)\bUnited States\b|\bUSA?\b|\bU\.S\.")


def is_us(location: str, worldwide: bool = True) -> bool:
    """Best reading of a board's free-text location: US, or not. With `worldwide`,
    "Worldwide" / "Anywhere" count as open to the US."""
    loc = location or ""
    if worldwide and WORLDWIDE.search(loc):
        return True
    if ABROAD_CITY.search(loc) and not US_NAMED.search(loc):
        return False
    if LATAM.search(loc) and not US_NAMED.search(loc):
        return False
    if US_WORDS.search(loc) or STATE_CODE.search(loc) or STATE_NAMES.search(loc):
        return True
    if OTHER_COUNTRY.search(loc):
        return False
    return not loc.strip() or bool(re.fullmatch(r"(?i)\W*(remote|anywhere)\W*", loc))


def places(names, worldwide: bool = False) -> list[dict[str, Any]]:
    """A job's places as the `locations` field the us_location check reads (#19):
    [{"name": "Toronto, Canada", "us": False}, ...], blanks and repeats dropped."""
    out: list[dict[str, Any]] = []
    for name in names or []:
        name = " ".join(str(name or "").split())
        if name and all(p["name"] != name for p in out):
            out.append({"name": name, "us": is_us(name, worldwide=worldwide)})
    return out


def workplace(location: str, kind: str = "") -> str:
    """The shared workplace wording from a board's location text or work type, so
    the eligibility check applies office rules the same way for every source:
    "Remote", "Hybrid", "In-Office", or "" when the board doesn't say."""
    text = f"{location} {kind}"
    if re.search(r"(?i)\bhybrid\b", text):
        return "Hybrid"
    if re.search(r"(?i)\bon-?site\b|\bin[- ]office\b|\bin office\b", text):
        return "In-Office"
    if re.search(r"(?i)\bremote\b", text):
        return "Remote"
    return ""


def description_lines(raw: str) -> list[str]:
    """Posting HTML -> lines with "## " headings and "• " bullets (the shared
    description format), so the stack check can find the required section."""
    body = re.sub(r"<li[^>]*>", "\n• ", raw or "", flags=re.I)
    body = re.sub(r"<(b|strong|h[1-6])[^>]*>", "\n## ", body, flags=re.I)
    body = re.sub(r"</(b|strong|h[1-6])>", "\n", body, flags=re.I)
    body = re.sub(r"<(br|p|div|ul|ol)[^>]*>", "\n", body, flags=re.I)
    lines = []
    for raw_line in html.unescape(re.sub(r"<[^>]+>", " ", body)).split("\n"):
        line = " ".join(raw_line.split())
        if line and line != "##":
            lines.append(line)
    return lines


def salary_text(low: Any, high: Any, period: str = "annual") -> str:
    """The shared salary wording, "120K-150K Annually", from numbers (0 / None =
    not listed; a non-annual period gives "")."""
    try:
        lo, hi = int(float(low or 0)), int(float(high or 0))
    except (TypeError, ValueError):
        return ""
    if (not lo and not hi) or (period or "annual").lower() not in ("annual", "year", "yearly"):
        return ""
    k = lambda n: f"{round(n / 1000)}K"  # noqa: E731
    return f"{k(lo)}-{k(hi)} Annually" if lo and hi and lo != hi else f"{k(lo or hi)} Annually"


def parse_iso(text: str | None) -> dt.datetime | None:
    try:
        when = dt.datetime.fromisoformat(text) if text else None
    except ValueError:
        return None
    return when.replace(tzinfo=dt.UTC) if when and when.tzinfo is None else when


def parse_epoch(n: Any) -> dt.datetime | None:
    try:
        return dt.datetime.fromtimestamp(int(n), dt.UTC) if n else None
    except (TypeError, ValueError, OverflowError):
        return None


class FeedSource(Source):
    """A source whose listing already carries each job's description.

    Subclasses set `name`, `description`, `terms`, the floors below, `defaults`,
    and write pages() with self.get_json(url), self.job(...) and self.keep(...).
    details() then returns the kept description without another request.
    """

    min_delay = 1.0  # seconds between requests; the config can't go below it
    min_cache_hours = 0.0  # reuse a response at least this long
    days_slack = 0  # extra days on the days filter (a board that publishes late)
    handles = frozenset({"days", "location", "keywords"})
    settings_schema = {
        "max_requests": {"type": "int", "min": 1, "label": "Requests per run, at most"},
        "delay_seconds": {
            "type": "list[number]",
            "label": "Pause between requests (seconds, min-max)",
            "help": "The source's own floor applies whatever you set",
        },
        "cache_hours": {"type": "number", "min": 0, "label": "Keep fetched pages for (hours)"},
    }
    defaults: dict[str, Any] = {"max_requests": 10, "delay_seconds": [2.0, 4.0], "cache_hours": 1}

    def setup(self):
        s = self.settings
        if s["max_requests"] < 1:
            raise PluginError(f"[plugins.{self.name}] max_requests must be 1 or more")
        lo, hi = (float(x) for x in s["delay_seconds"])
        self.delay = (max(lo, self.min_delay), max(hi, lo, self.min_delay))
        self.cache_hours = max(float(s["cache_hours"]), self.min_cache_hours)
        self._http: Any = None
        self._descriptions: dict[str, str] = {}

    @property
    def http(self):
        if self._http is None:
            cache = self.ctx.paths.jobs / "feeds" / self.name
            self._http = Http(self.settings["max_requests"], cache, self.delay, self.cache_hours / 24)
        return self._http

    def get_json(self, url: str) -> Any:
        try:
            status, text = self.http.get(url)
        except Budget as e:
            raise RateLimited(str(e)) from None
        if status != 200:
            raise ValueError(f"{url}: HTTP {status}")
        return json.loads(text)

    def keep(self, job: Job, when: dt.datetime | None, tags: list[str]) -> bool:
        """Whether a listed job passes the shared filters this source handles."""
        f = self.filters
        if "location" in self.handles and f.location == "us" and not job["is_us"]:
            return False
        if "days" in self.handles and f.days and when is not None:
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.UTC)
            if dt.datetime.now(dt.UTC) - when > dt.timedelta(days=f.days + self.days_slack):
                return False
        if "keywords" in self.handles and f.keywords:
            text = " ".join([job["title"], *tags]).lower()
            if not any(k.lower() in text for k in f.keywords):
                return False
        return True

    def job(
        self,
        jid: Any,
        title: str | None,
        company: str | None,
        url: str,
        location: str | None,
        when: dt.datetime | None,
        salary: str = "",
        level: str = "",
        tags: list[str] | tuple[str, ...] = (),
        html: str | None = "",
        work: str = "Remote",
    ) -> Job:
        """A job dict in the shared format, ID "<name>:<jid>"; keeps `html` for details()."""
        job: Job = {
            "id": f"{self.name}:{jid}",
            "source": self.name,
            "title": (title or "").strip(),
            "company": (company or "").strip(),
            "url": url,
            "location": location or "",
            "workplace": work,
            "level": level,
            "salary": salary,
            "posted": posted_text(when) if when else "",
            "posted_at": local_iso(when) if when else "",
            "top_skills": ", ".join(t for t in tags if t),
            "industries": [],
            "is_us": is_us(location or ""),
        }
        self._descriptions[job["id"]] = html or ""
        return job

    def details(self, job):
        raw = self._descriptions.pop(job["id"], None)
        if raw is None:
            raise ValueError(f"{job['id']}: not in this run's listing (taken down?)")
        return description_lines(raw), {}
