"""Job source: Remotive remote jobs through its public API (one request per run, cached 6 h or more).

See README.md for the terms it follows and its settings.
"""

from rtk_core.api import Page
from rtk_source_kit import FeedSource, parse_iso


class Remotive(FeedSource):
    settings_help = {
        "max_requests": "The most requests one run sends this source. When it is reached the source stops and unchecked jobs are tried next run. Lower it to be gentler; raise it only within the site's terms.",
        "delay_seconds": "Each run waits a random time between these two numbers before the next request. Raising them makes runs slower and gentler on the site; the source's own minimum applies whatever you set. Example: [3.0, 6.0].",
        "cache_hours": "Pages already fetched are reused for this many hours instead of being requested again. Raise it to send fewer requests; lower it to see new postings sooner.",
        "categories": "The site's categories to keep. Empty keeps every category.",
    }
    name = "remotive"
    description = "Remotive remote jobs (public API: one request per run, cached 6 h or more)"
    terms = (
        "Public API: link back to the Remotive listing and name Remotive as the source; "
        "at most ~4 requests a day (cached 6 h+). https://remotive.com/api-documentation"
    )
    min_delay = 30.0  # over ~2 requests a minute is blocked
    min_cache_hours = 6.0  # "max. 4 times a day"
    days_slack = 1  # Remotive's API shows jobs 24 hours after they're posted
    max_pages = 1
    defaults = {
        "categories": ["Software Development"],  # Remotive's category names; [] = every category
        "max_requests": 2,
        "delay_seconds": [30.0, 40.0],
        "cache_hours": 6,
    }
    URL = "https://remotive.com/api/remote-jobs"

    def summary(self, days):
        return f"{self.URL} ({', '.join(self.settings['categories']) or 'all categories'})"

    def pages(self, days, max_pages):
        data = self.get_json(self.URL)
        wanted = {c.lower() for c in self.settings["categories"]}
        jobs = []
        for r in data.get("jobs", []):
            if wanted and (r.get("category") or "").lower() not in wanted:
                continue
            when, tags = parse_iso(r.get("publication_date")), list(r.get("tags") or [])
            j = self.job(
                r["id"],
                r.get("title"),
                r.get("company_name"),
                r.get("url"),
                r.get("candidate_required_location"),
                when,
                salary=r.get("salary") or "",
                tags=tags,
                html=r.get("description"),
            )
            if self.keep(j, when, tags):
                jobs.append(j)
        yield Page(1, 1, jobs)
