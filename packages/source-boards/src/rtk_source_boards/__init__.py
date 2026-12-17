"""Job source: company job boards on Greenhouse, Ashby and Lever, through their
public feeds (the same JSON the boards' own pages load; no login).

    [plugins.boards]
    boards = ["greenhouse:samsara", "ashby:notion", "lever:palantir"]
    names = { "greenhouse:samsara" = "Samsara" }   # company name to show (default: board name)
    max_requests = 120                            # per run: one per board + one per new job
    delay_seconds = [1.5, 3.0]                    # pause between requests (floor 1 s)
    cache_days = 1                                # reuse responses this long

Each board is one "page" in the run's progress. Job IDs are "<platform>:<board>:<id>",
so they never collide with Built In's. Boards don't say how old a listing is
(Greenhouse gives its last update), so the --days window doesn't filter here:
dedupe means each job is shown once, on the day it first appears.
"""

import datetime as dt
import html
import re

from rtk_ats import LISTERS, Budget, Http, get_job, lever_job
from rtk_core.api import Page, RateLimited, Source
from rtk_core.plugins import PluginError
from rtk_core.util import posted_text
from rtk_eligibility.rules import CODES, STATES

URLS = {
    "greenhouse": "https://boards.greenhouse.io/{board}/jobs/{id}",
    "ashby": "https://jobs.ashbyhq.com/{board}/{id}",
    "lever": "https://jobs.lever.co/{board}/{id}",
}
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


def is_us(location):
    """Best reading of a board's free-text location: US, or not."""
    loc = location or ""
    if US_WORDS.search(loc) or STATE_CODE.search(loc) or STATE_NAMES.search(loc):
        return True
    if OTHER_COUNTRY.search(loc):
        return False
    return not loc.strip() or bool(re.fullmatch(r"(?i)\W*(remote|anywhere)\W*", loc))


def workplace(location, kind=""):
    """Built In-style workplace from a board's location text or work type, so the
    eligibility check applies office rules the same way: "Remote", "Hybrid",
    "In-Office", or "" when the board doesn't say."""
    text = f"{location} {kind}"
    if re.search(r"(?i)\bhybrid\b", text):
        return "Hybrid"
    if re.search(r"(?i)\bon-?site\b|\bin[- ]office\b|\bin office\b", text):
        return "In-Office"
    if re.search(r"(?i)\bremote\b", text):
        return "Remote"
    return ""


def description_lines(raw):
    """Posting HTML -> lines with "## " headings and "• " bullets (like Built In's),
    so the stack check can find the required section."""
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


class Boards(Source):
    name = "boards"
    description = "Company job boards on Greenhouse, Ashby and Lever (public feeds)"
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
                    posted = posted_text(dt.datetime.fromisoformat(updated)) if updated else ""
                except ValueError:
                    posted = ""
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
                        "top_skills": "",
                        "industries": [],
                        "is_us": is_us(loc),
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
        return lines, {"apply_url": got.get("url", "")}
