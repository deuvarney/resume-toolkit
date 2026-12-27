"""Template job source: copy this folder to start a source for another job board.

It reads a made-up board ("Example Jobs") whose public JSON feed looks like:

    GET https://jobs.example.com/api/jobs?page=1&q=software+engineer
    {"jobs": [{"id": 7, "title": "...", "company": "...", "location": "Remote - US",
               "remote": true, "posted_at": "2026-12-01T09:00:00Z",
               "url": "https://jobs.example.com/jobs/7", "salary_min": 150000,
               "salary_max": 180000, "tags": ["react"], "description_html": "<p>...</p>"}],
     "next_page": 2}

Change BASE_URL, map the board's fields in `to_job`, set `terms`, and keep the
pacing rules. See docs/writing-a-source.md. A board whose listing already has each
description can subclass rtk_source_kit.FeedSource instead and skip most of this
(see packages/source-remoteok for a short one).
"""

import datetime as dt
import json
from typing import Any
from urllib.parse import urlencode

from rtk_core.api import Page, RateLimited, Source
from rtk_source_kit import Budget, Http, description_lines, is_us, parse_iso, posted_text, salary_text


class ExampleBoard(Source):
    name = "example_board"  # the name a profile uses: sources = ["example_board"]
    api = 1  # the plugin API this targets (rtk_core.PLUGIN_API); see VERSIONING.md
    description = "Example Jobs board (public JSON feed)"
    terms = "Public feed for personal use; link to the listing. robots.txt allows /api/. https://jobs.example.com/terms"
    max_pages = 5  # the most listing pages one run may read, whatever --max-pages says
    # Filters this source applies itself; the engine applies workplace and max_jobs.
    handles = frozenset({"days", "keywords", "location"})
    # Board-specific settings, read from [plugins.example_board]; documented in the README.
    defaults: dict[str, Any] = {
        "keywords": ["software engineer"],  # used when the run's filters have no keywords
        "max_requests": 10,  # per run
        "delay_seconds": [2.0, 4.0],  # pause between requests
        "cache_hours": 3,
    }
    BASE_URL = "https://jobs.example.com/api/jobs"
    MIN_DELAY = 2.0  # a floor the config can't lower

    def setup(self):
        lo, hi = (float(x) for x in self.settings["delay_seconds"])
        self.delay = (max(lo, self.MIN_DELAY), max(hi, lo, self.MIN_DELAY))
        self._http: Any = None
        self._descriptions: dict[str, str] = {}

    @property
    def http(self):
        """Polite HTTP: an honest user agent, a request cap, a pause, a cache, and
        a stop on 429/503 (raised as Budget)."""
        if self._http is None:
            cache = self.ctx.paths.jobs / "feeds" / self.name
            self._http = Http(self.settings["max_requests"], cache, self.delay, self.settings["cache_hours"] / 24)
        return self._http

    def summary(self, days):
        """One line for the startup banner."""
        return f"{self.BASE_URL} (q = {', '.join(self.queries())})"

    def queries(self):
        return list(self.filters.keywords) or list(self.settings["keywords"])

    def pages(self, days, max_pages):
        n = 0
        for q in self.queries():
            page: int | None = 1
            while page and n < max_pages:
                n += 1
                params = {"page": page, "q": q} | ({"country": "US"} if self.filters.location == "us" else {})
                try:
                    status, text = self.http.get(f"{self.BASE_URL}?{urlencode(params)}")
                except Budget as e:
                    raise RateLimited(str(e)) from None  # the engine stops politely
                if status != 200:
                    raise ValueError(f"listing page {page}: HTTP {status}")
                data = json.loads(text)
                jobs = [self.to_job(r) for r in data.get("jobs", [])]
                yield Page(n, max_pages, [j for j in jobs if self.recent(j, days)])
                page = data.get("next_page")

    def to_job(self, r):
        """The board's fields -> a job dict (rtk_core.api.JOB_FIELDS)."""
        when = parse_iso(r.get("posted_at"))
        jid = f"{self.name}:{r['id']}"  # prefixed, so it never collides with another source's IDs
        lo, hi = r.get("salary_min"), r.get("salary_max")
        self._descriptions[jid] = r.get("description_html") or ""
        return {
            "id": jid,
            "source": self.name,
            "title": r["title"],
            "company": r.get("company", ""),
            "url": r["url"],  # the board's own listing: attribution
            "location": r.get("location", ""),
            "workplace": "Remote" if r.get("remote") else "",  # "" = the board doesn't say
            "level": "",
            "salary": salary_text(lo, hi),
            "posted": posted_text(when) if when else "",
            "top_skills": ", ".join(r.get("tags", [])),
            "industries": [],
            "is_us": is_us(r.get("location", "")),
            "_when": when.isoformat() if when else "",
        }

    def recent(self, job, days):
        when = job.pop("_when", "")
        if not when or not days:
            return True
        return dt.datetime.now(dt.UTC) - dt.datetime.fromisoformat(when) <= dt.timedelta(days=days)

    def details(self, job):
        """(description lines, extra fields). This board's listing already has the
        description; a board that doesn't would fetch the job page here."""
        raw = self._descriptions.pop(job["id"], None)
        if raw is None:
            raise ValueError(f"{job['id']}: not in this run's listing")
        return description_lines(raw), {}
