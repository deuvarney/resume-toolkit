"""Job source: Jobicy remote jobs through its public API (one request per run).

See README.md for the terms it follows and its settings.
"""

from typing import Any
from urllib.parse import urlencode

from rtk_core.api import Page
from rtk_source_kit import FeedSource, parse_iso, salary_text


class Jobicy(FeedSource):
    name = "jobicy"
    description = "Jobicy remote jobs (public API: one request per run, last 7 days)"
    terms = (
        "Public API, no key: credit Jobicy as the source with a link to its listing; don't present "
        "listings as your own; mark closed jobs unavailable. https://jobi.cy/apidocs"
    )
    min_delay = 2.0
    max_pages = 3
    defaults: dict[str, Any] = {
        "industry": "engineering",  # Jobicy's industry slug ("" = all)
        "count": 100,  # jobs per request (1-100)
        "pages": 1,  # follow nextCursor this many times in all
        "max_requests": 3,
        "delay_seconds": [2.0, 4.0],
        "cache_hours": 2,  # the feed updates with a three-hour delay anyway
    }
    URL = "https://jobicy.com/api/jobs"

    def url(self, cursor=""):
        s, f = self.settings, self.filters
        params: dict[str, Any] = {"count": max(1, min(100, int(s["count"])))}
        if f.location == "us":
            params["geo"] = "usa"
        if s["industry"]:
            params["industry"] = s["industry"]
        if f.keywords:
            params["tag"] = ",".join(f.keywords)[:140]  # commas mean "any of these"
        if cursor:
            params["cursor"] = cursor
        return f"{self.URL}?{urlencode(params)}"

    def summary(self, days):
        return self.url()

    def pages(self, days, max_pages):
        total = max(1, min(max_pages, int(self.settings["pages"])))
        cursor = ""
        for n in range(1, total + 1):
            data = self.get_json(self.url(cursor))
            jobs = []
            for r in data.get("jobs") or []:
                when = parse_iso(r.get("pubDate"))
                period = "annual" if (r.get("salaryPeriod") or "yearly") in ("yearly", "annual") else "other"
                salary = (
                    salary_text(r.get("salaryMin"), r.get("salaryMax"), period)
                    if (r.get("salaryCurrency") or "USD") == "USD"
                    else ""
                )
                level = r.get("jobLevel") or ""
                j = self.job(
                    r["id"],
                    r.get("jobTitle"),
                    r.get("companyName"),
                    r.get("url") or f"https://jobicy.com/jobs/{r.get('jobSlug', r['id'])}",
                    r.get("jobGeo"),
                    when,
                    salary=salary,
                    level="" if level == "Any" else level,
                    html=r.get("jobDescription"),
                )
                if self.keep(j, when, list(r.get("jobIndustry") or [])):
                    jobs.append(j)
            yield Page(n, total, jobs)
            cursor = data.get("nextCursor") or ""
            if not data.get("hasMore") or not cursor:
                return
