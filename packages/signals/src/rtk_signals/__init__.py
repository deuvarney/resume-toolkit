"""Company signals on job cards: employee ratings, recent layoffs, research links.

    [plugins.company_signals]
    ratings_file = "reference/company-ratings.csv"
    layoffs_dir = "reference/layoffs"
    research_links = [["Glassdoor", "https://www.glassdoor.com/Search/results.htm?keyword={q}"], ...]
    ...                       # scoring and staleness: see examples/user/toolkit.toml

Reads local files only. Review sites forbid automated access, so ratings are
saved by hand and layoff data comes from CSV exports you download.
"""

import urllib.parse

from rtk_core.api import Scorer

from . import core
from .core import due_for_lookup, load, load_checks, load_layoffs, load_ratings, summarize  # noqa: F401


class CompanySignals(Scorer):
    settings_help = {
        "ratings_file": "Path to your company ratings CSV. Ratings on job cards and their points come from it; nothing is fetched.",
        "layoffs_dir": "Folder of layoff and WARN files you downloaded. A company listed in them gets a chip on its cards.",
        "stale_after_days": "A rating checked longer ago than this is shown as expired and listed to look up again.",
        "low_rating": "A rating below this is highlighted on the card as low.",
        "min_reviews": "A rating with fewer reviews than this is shown but earns no points, since a few reviews say little.",
        "neutral_rating": "The rating worth zero points. Companies above it gain points and those below lose them.",
        "points_per_star": "Points added or removed for each star above or below the neutral rating.",
        "points_max": "The most points a rating can add or remove.",
        "layoff_window_days": "Only layoffs this recent are shown on a card.",
        "layoff_penalty": "Points taken off a company with a recent layoff. 0 shows the chip without changing the score.",
        "research_links": "[label, URL] pairs shown on each card to look a company up yourself; {company} in the URL becomes its name.",
    }
    name = "company_signals"
    description = "Employee rating and recent layoffs on each match (from your files), plus research links"
    defaults = {
        "ratings_file": "reference/company-ratings.csv",
        "layoffs_dir": "reference/layoffs",
        "stale_after_days": 90,
        "low_rating": 3.5,
        "min_reviews": 25,
        "neutral_rating": 3.5,
        "points_per_star": 4,
        "points_max": 8,
        "layoff_window_days": 365,
        "layoff_penalty": 0,
        "research_links": [],
    }

    def setup(self):
        if self.ctx:
            self.settings["_home"] = str(self.ctx.paths.home)
        self._cache = None

    def files(self):
        cfg = self.settings
        return [
            core._path(cfg["ratings_file"], cfg.get("_home")),
            core._path(cfg["layoffs_dir"], cfg.get("_home")),
        ] + core.layoff_files(cfg)

    def signals(self):
        sig = tuple((str(p), p.stat().st_mtime_ns if p.exists() else None) for p in self.files())
        if self._cache is None or self._cache[0] != sig:
            self._cache = (sig, core.load(self.settings))
        return self._cache[1]

    def research_links(self, company):
        """[label, url] lookups; plain links you click, never fetched."""
        if not company:
            return []
        q = urllib.parse.quote_plus(company)
        return [
            [label, url.replace("{q}", q)]
            for label, url in self.settings.get("research_links", [])
            if url.startswith("https://")
        ]

    def annotate(self, view, job):
        if view["status"] in ("match", "less"):
            view["signals"] = core.summarize(job.get("company", ""), self.signals(), self.settings)
            view["research"] = self.research_links(job.get("company", ""))

    def score(self, view, job):
        if view.get("signals"):
            return core.score(view["signals"], self.settings)
        return 0, []
