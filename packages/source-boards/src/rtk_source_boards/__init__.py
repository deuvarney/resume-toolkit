"""Job source: company job boards on Greenhouse, Ashby and Lever, through their
public feeds (the same JSON the boards' own pages load; no login).

    [plugins.boards]
    boards = ["greenhouse:samsara", "ashby:notion", "lever:palantir"]
    names = { "greenhouse:samsara" = "Samsara" }   # company name to show (default: board name)
    max_requests = 120                            # per run: one per board + one per new job
    delay_seconds = [1.5, 3.0]                    # pause between requests (floor 1 s)
    cache_days = 1                                # reuse responses this long

Each board is one "page" in the run's progress. Job IDs are "<platform>:<board>:<id>",
so they never collide with another source's. Boards don't say how old a listing is
(Greenhouse gives its last update), so the --days window doesn't filter here:
dedupe means each job is shown once, on the day it first appears.
"""

import datetime as dt

from rtk_ats import LISTERS, get_job, lever_job
from rtk_core.api import Page, RateLimited, Source
from rtk_core.plugins import PluginError
from rtk_core.util import local_iso, posted_text
from rtk_source_kit import Budget, Http, description_lines, places, workplace
from rtk_source_kit import is_us as kit_is_us

__all__ = ["Boards", "description_lines", "is_us", "workplace"]

URLS = {
    "greenhouse": "https://boards.greenhouse.io/{board}/jobs/{id}",
    "ashby": "https://jobs.ashbyhq.com/{board}/{id}",
    "lever": "https://jobs.lever.co/{board}/{id}",
}


def is_us(location):
    """A board's location text: US or not. A company board's "Worldwide" isn't read
    as US here (company boards often mean "anywhere but the US office")."""
    return kit_is_us(location, worldwide=False)


class Boards(Source):
    settings_help = {
        "boards": "The company job boards to read, as platform:name (greenhouse, ashby or lever). Add a company to watch it; remove it to stop.",
        "max_requests": "The most requests one run sends this source. When it is reached the source stops and unchecked jobs are tried next run. Lower it to be gentler; raise it only within the site's terms.",
        "delay_seconds": "Each run waits a random time between these two numbers before the next request. Raising them makes runs slower and gentler on the site; the source's own minimum applies whatever you set. Example: [3.0, 6.0].",
        "cache_days": "Pages already fetched are reused for this many days instead of being requested again. Raise it to send fewer requests; lower it to see new postings sooner.",
        "names": 'Display names for boards whose address does not spell the company well, as "platform:name" = "Company".',
    }
    name = "boards"
    description = "Company job boards on Greenhouse, Ashby and Lever (public feeds)"
    terms = (
        "The public job-board APIs Greenhouse, Ashby and Lever publish for embedding a company's jobs; "
        "no login; paced (1 s floor), capped and cached."
    )
    settings_schema = {
        "boards": {"type": "list", "advanced": True, "label": "Company boards"},
        "max_requests": {"type": "int", "min": 1, "label": "Requests per run, at most"},
        "delay_seconds": {"type": "list[number]", "min": 1.0, "label": "Pause between requests (seconds, min-max)"},
        "cache_days": {"type": "number", "min": 0, "label": "Keep fetched pages for (days)"},
    }
    defaults = {"boards": [], "names": {}, "max_requests": 120, "delay_seconds": [1.5, 3.0], "cache_days": 1}
    default_days = 1

    def setup(self):
        s = self.settings
        self.boards = []
        for b in s["boards"]:
            platform, _, board = b.partition(":")
            if platform not in LISTERS or not board:
                raise PluginError(
                    f"[plugins.boards] {b!r}: use '<platform>:<board>' with platform one of {', '.join(LISTERS)}"
                )
            self.boards.append((platform, board))
        self.max_pages = max(1, len(self.boards))
        self._http = None
        self._lever_html = {}

    @property
    def http(self):
        if self._http is None:
            cache = self.ctx.paths.jobs / "ats" / "cache"
            self._http = Http(
                self.settings["max_requests"], cache, tuple(self.settings["delay_seconds"]), self.settings["cache_days"]
            )
        return self._http

    def summary(self, days):
        return (
            f"{len(self.boards)} boards: "
            + ", ".join(f"{p}:{b}" for p, b in self.boards[:6])
            + ("…" if len(self.boards) > 6 else "")
        )

    def company(self, platform, board):
        return self.settings["names"].get(f"{platform}:{board}") or board.replace("-", " ").title()

    def pages(self, days, max_pages):
        total = min(max_pages, len(self.boards))
        for n, (platform, board) in enumerate(self.boards[:total], 1):
            try:
                listed = LISTERS[platform](self.http, board)
            except Budget as e:
                raise RateLimited(str(e)) from None
            if listed is None:
                self.ctx.error(f"{platform}:{board}: board not found (renamed or closed?)")
                continue
            jobs = []
            for j in listed:
                jid = f"{platform}:{board}:{j['id']}"
                if platform == "lever" and j.get("_html"):
                    self._lever_html[jid] = j["_html"]  # the listing has the whole posting
                updated = j.get("updated", "")
                try:
                    when = dt.datetime.fromisoformat(updated) if updated else None
                except ValueError:
                    when = None
                posted = posted_text(when) if when else ""
                loc = j.get("location") or ""
                jobs.append(
                    {
                        "id": jid,
                        "source": self.name,
                        "title": j["title"],
                        "company": self.company(platform, board),
                        "url": j.get("url") or URLS[platform].format(board=board, id=j["id"]),
                        "location": loc,
                        "workplace": workplace(loc, j.get("workplace", "")),
                        "level": "",
                        "salary": "",
                        "posted": posted,
                        # the board's own timestamp (last update for some boards), local time
                        "posted_at": local_iso(when) if when else "",
                        "top_skills": "",
                        "industries": [],
                        "is_us": is_us(loc),
                        "locations": places(j.get("locations")) if len(j.get("locations") or []) > 1 else [],
                        "group": f"{platform}:{board}",  # a run's max_jobs is shared across boards
                    }
                )
            yield Page(n, total, jobs)

    def details(self, job):
        platform, board, jid = job["id"].split(":", 2)
        listed_html = self._lever_html.pop(job["id"], None)
        if listed_html:  # Lever: the listing already had the posting; no request needed
            return description_lines(listed_html), {"apply_url": f"https://jobs.lever.co/{board}/{jid}/apply"}
        try:
            if platform == "lever":
                got = lever_job(self.http, board, jid)
            else:
                got = get_job(self.http, platform, board, jid)
        except Budget as e:
            raise RateLimited(str(e)) from None
        if not got:
            raise ValueError(f"{platform}:{board}: job {jid} not found (closed?)")
        lines = description_lines(got["html"]) if got.get("html") else got["lines"]
        info = {"apply_url": got.get("url", "")}
        if len(got.get("locations") or []) > 1:  # several offices on the job page (#19)
            info["locations"] = places(got["locations"])
        return lines, info
