"""rtk-source-remotive with the network replaced by canned responses (made-up companies and jobs)."""

import datetime as dt
import json

import pytest

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_remotive import Remotive

NOW = dt.datetime.now(dt.UTC)
RECENT, OLD = (NOW - dt.timedelta(hours=5)), (NOW - dt.timedelta(days=20))
BODY = "<h3>Requirements</h3><ul><li>5+ years of TypeScript and React</li><li>AWS</li></ul>"


class FakeHttp:
    def __init__(self, answers):
        self.answers, self.urls = answers, []

    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        for prefix, data in self.answers.items():
            if url.startswith(prefix):
                return 200, json.dumps(data(url) if callable(data) else data)
        return 404, ""


def make(cls, tmp_path, answers, settings=None, **filters):
    src = cls(sandbox(tmp_path), settings or {})
    src._http = FakeHttp(answers)
    src.use_filters(Filters(**filters))
    return src


REMOTIVE = {
    "0-legal-notice": "…",
    "jobs": [
        {
            "id": 101,
            "url": "https://remotive.com/remote-jobs/software-dev/senior-engineer-101",
            "title": "Senior Software Engineer",
            "company_name": "Acme",
            "category": "Software Development",
            "tags": ["react", "typescript"],
            "publication_date": (NOW - dt.timedelta(hours=30)).isoformat(timespec="seconds"),
            "candidate_required_location": "USA",
            "salary": "$150k - $180k",
            "description": BODY,
        },
        {
            "id": 102,
            "url": "https://remotive.com/remote-jobs/sales/account-exec-102",
            "title": "Account Executive",
            "company_name": "Acme",
            "category": "Sales",
            "tags": [],
            "publication_date": RECENT.isoformat(timespec="seconds"),
            "candidate_required_location": "USA",
            "description": "<p>Sell</p>",
        },
        {
            "id": 103,
            "url": "https://remotive.com/remote-jobs/software-dev/engineer-103",
            "title": "Frontend Engineer",
            "company_name": "Globex",
            "category": "Software Development",
            "tags": [],
            "publication_date": RECENT.isoformat(timespec="seconds"),
            "candidate_required_location": "Europe, EMEA",
            "description": BODY,
        },
    ],
}


def test_remotive_contract_category_location_and_late_days(tmp_path):
    src = make(Remotive, tmp_path, {Remotive.URL: REMOTIVE})
    jobs = check_source(src)
    # sales is outside the categories; Europe-only isn't US; the 30-hour-old job passes a
    # 1-day window because Remotive publishes 24 hours late
    assert [j["id"] for j in jobs] == ["remotive:101"]
    j = jobs[0]
    assert j["workplace"] == "Remote" and j["is_us"] and j["top_skills"] == "react, typescript"
    assert j["url"].startswith("https://remotive.com/")  # attribution: the card links to Remotive


def test_remotive_pacing_floors_cannot_be_lowered(tmp_path):
    src = Remotive(sandbox(tmp_path), {"delay_seconds": [1, 2], "cache_hours": 0})
    assert src.delay[0] >= 30 and src.cache_hours >= 6


def test_remotive_details_come_from_the_listing(tmp_path):
    src = make(Remotive, tmp_path, {Remotive.URL: REMOTIVE})
    job = next(iter(src.pages(1, 1))).jobs[0]
    lines, extra = src.details(job)
    assert "## Requirements" in lines and "• 5+ years of TypeScript and React" in lines and extra == {}
    assert len(src.http.urls) == 1  # one request for the whole run
    with pytest.raises(ValueError):
        src.details(job)  # taken from the listing once
