"""Job source: Himalayas remote jobs through its public API (search by keyword and country, 20 a page).

See README.md for the terms it follows and its settings.
"""

from typing import Any
from urllib.parse import urlencode

from rtk_core.api import Page
from rtk_source_kit import FeedSource, parse_epoch, salary_text


class Himalayas(FeedSource):
    settings_help = {
        "max_requests": "The most requests one run sends this source. When it is reached the source stops and unchecked jobs are tried next run. Lower it to be gentler; raise it only within the site's terms.",
        "delay_seconds": "Each run waits a random time between these two numbers before the next request. Raising them makes runs slower and gentler on the site; the source's own minimum applies whatever you set. Example: [3.0, 6.0].",
        "cache_hours": "Pages already fetched are reused for this many hours instead of being requested again. Raise it to send fewer requests; lower it to see new postings sooner.",
        "keywords": "What to search for. Each entry is searched separately, unless the run's filters give their own keywords.",
        "pages_per_keyword": "Result pages read for each search. More finds older postings and sends more requests.",
        "sort": "The order asked of the site, such as recent.",
        "seniority": "Seniority levels to ask the site for. Empty asks for all of them.",
    }
    name = "himalayas"
    description = "Himalayas remote jobs (public API: search by keyword and country, 20 a page)"
    terms = (
        "API terms (personal integrations allowed): Apply uses the API's applicationLink unchanged; "
        "link to Himalayas; don't pass jobs on to other boards. https://himalayas.app/api"
    )
    min_delay = 2.0
    max_pages = 10
    handles = frozenset({"days", "location", "keywords"})
    defaults = {
        "keywords": ["software engineer"],  # used when the run's filters have no keywords
        "pages_per_keyword": 2,
        "sort": "recent",  # 'recent' or 'relevant' (Himalayas' default is relevance: weeks-old jobs first)
        "seniority": [],  # e.g. ["Senior"]; [] = any (Entry-level, Mid-level, Senior, Manager, ...)
        "max_requests": 10,
        "delay_seconds": [3.0, 6.0],
        "cache_hours": 3,
    }
    URL = "https://himalayas.app/jobs/api/search"

    def queries(self):
        return list(self.filters.keywords) or list(self.settings["keywords"])

    def summary(self, days):
        return f"{self.URL} (q = {', '.join(self.queries())}; {self.settings['pages_per_keyword']} pages each)"

    def url(self, q, page):
        params: dict[str, Any] = {"q": q, "page": page}
        if self.filters.location == "us":
            params["country"] = "US"
        if self.settings["sort"]:
            params["sort"] = self.settings["sort"]
        if self.settings["seniority"]:
            params["seniority"] = ",".join(self.settings["seniority"])
        return f"{self.URL}?{urlencode(params)}"

    def pages(self, days, max_pages):
        plan = [(q, p) for q in self.queries() for p in range(1, self.settings["pages_per_keyword"] + 1)]
        plan = plan[:max_pages]
        seen: set[str] = set()
        done_q: set[str] = set()
        for n, (q, page) in enumerate(plan, 1):
            if q in done_q:
                continue
            data = self.get_json(self.url(q, page))
            rows = data.get("jobs") or []
            if not rows:
                done_q.add(q)  # no more pages for this keyword
            jobs = []
            for r in rows:
                guid = r.get("guid") or r.get("applicationLink")
                if not guid or guid in seen:
                    continue
                seen.add(guid)
                places = r.get("locationRestrictions") or []
                location = ", ".join(places) if places else "Worldwide"
                when = parse_epoch(r.get("pubDate"))
                slug = guid.rstrip("/").rsplit("/", 1)[-1]
                j = self.job(
                    f"{r.get('companySlug') or 'job'}:{slug}",
                    r.get("title"),
                    r.get("companyName"),
                    r.get("applicationLink") or guid,
                    location,
                    when,
                    salary=salary_text(r.get("minSalary"), r.get("maxSalary"), r.get("salaryPeriod") or "annual")
                    if (r.get("currency") or "USD") == "USD"
                    else "",
                    level=", ".join(r.get("seniority") or []),
                    html=r.get("description"),
                )
                j["apply_url"] = r.get("applicationLink") or ""
                # the search ran with q (and country), so keywords/location are applied at the site
                if self.keep(j, when, [q]):
                    jobs.append(j)
            yield Page(n, len(plan), jobs)
