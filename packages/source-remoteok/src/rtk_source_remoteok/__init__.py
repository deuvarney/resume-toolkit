"""Job source: Remote OK remote jobs through its public API (one request per run).

See README.md for the terms it follows and its settings.
"""

from rtk_core.api import Page
from rtk_source_kit import FeedSource, parse_epoch, parse_iso, salary_text


class RemoteOK(FeedSource):
    settings_help = {
        "max_requests": "The most requests one run sends this source. When it is reached the source stops and unchecked jobs are tried next run. Lower it to be gentler; raise it only within the site's terms.",
        "delay_seconds": "Each run waits a random time between these two numbers before the next request. Raising them makes runs slower and gentler on the site; the source's own minimum applies whatever you set. Example: [3.0, 6.0].",
        "cache_hours": "Pages already fetched are reused for this many hours instead of being requested again. Raise it to send fewer requests; lower it to see new postings sooner.",
        "tag": "The site's tag to ask for, such as dev. The run's keywords replace it when you set them.",
    }
    name = "remoteok"
    description = "Remote OK remote jobs (public API: one request per run)"
    terms = (
        "Public API: link back to the Remote OK listing and name Remote OK as the source; "
        "no logo. robots.txt: 1 s crawl delay. https://remoteok.com/api"
    )
    min_delay = 1.0
    days_slack = 1  # its newest listings are often just over a day old
    max_pages = 1
    defaults = {"tag": "dev", "max_requests": 2, "delay_seconds": [2.0, 4.0], "cache_hours": 3}
    URL = "https://remoteok.com/api"

    def url(self):
        tag = self.settings["tag"]
        return f"{self.URL}?tag={tag}" if tag else self.URL

    def summary(self, days):
        return self.url()

    def pages(self, days, max_pages):
        data = self.get_json(self.url())
        jobs = []
        for r in data:
            if not isinstance(r, dict) or "id" not in r or "position" not in r:
                continue  # the first item is the legal notice
            when, tags = parse_iso(r.get("date")) or parse_epoch(r.get("epoch")), list(r.get("tags") or [])
            j = self.job(
                r["id"],
                r.get("position"),
                r.get("company"),
                r.get("url") or f"https://remoteok.com/remote-jobs/{r['id']}",
                r.get("location"),
                when,
                salary=salary_text(r.get("salary_min"), r.get("salary_max")),
                # no tags as top skills: Remote OK's are broad ("dev", "digital nomad"), so the
                # skills scorer reads the description instead
                html=r.get("description"),
            )
            if self.keep(j, when, tags):
                jobs.append(j)
        yield Page(1, 1, jobs)
