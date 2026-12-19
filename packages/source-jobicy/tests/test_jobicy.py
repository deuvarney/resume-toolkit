"""rtk-source-jobicy with the network replaced by canned responses (made-up companies and jobs)."""

import datetime as dt
import json

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_jobicy import Jobicy

NOW = dt.datetime.now(dt.UTC)
BODY = "<h3>Requirements</h3><ul><li>5+ years of TypeScript and React</li></ul>"


def feed(url):
    second = "cursor=" in url
    jobs = [
        {
            "id": 7 if not second else 8,
            "url": f"https://jobicy.com/jobs/{7 if not second else 8}-senior-engineer",
            "jobTitle": "Senior Software Engineer",
            "companyName": "Acme",
            "jobIndustry": ["Software Engineering"],
            "jobGeo": "USA",
            "jobLevel": "Senior",
            "jobDescription": BODY,
            "pubDate": (NOW - dt.timedelta(hours=4)).isoformat(),
            "salaryMin": 150000,
            "salaryMax": 180000,
            "salaryCurrency": "USD",
            "salaryPeriod": "yearly",
        },
        {
            "id": 9,
            "url": "https://jobicy.com/jobs/9-engineer",
            "jobTitle": "Software Engineer",
            "companyName": "Globex",
            "jobIndustry": ["Software Engineering"],
            "jobGeo": "Europe",
            "jobLevel": "Any",
            "jobDescription": BODY,
            "pubDate": NOW.isoformat(),
        },
    ]
    return {"jobs": jobs[:1] if second else jobs, "hasMore": not second, "nextCursor": "" if second else "abc"}


class FakeHttp:
    def __init__(self):
        self.urls = []

    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        return 200, json.dumps(feed(url))


def make(tmp_path, settings=None, **filters):
    src = Jobicy(sandbox(tmp_path), settings or {})
    src._http = FakeHttp()
    src.use_filters(Filters(**filters))
    return src


def test_contract_location_and_fields(tmp_path):
    src = make(tmp_path)
    jobs = check_source(src)
    assert [j["id"] for j in jobs] == ["jobicy:7"]  # the Europe-only job isn't US
    j = jobs[0]
    assert j["salary"] == "150K-180K Annually" and j["level"] == "Senior" and j["workplace"] == "Remote"
    assert j["url"].startswith("https://jobicy.com/")  # attribution: the card links to Jobicy


def test_filters_go_to_the_site_and_pages_follow_the_cursor(tmp_path):
    src = make(tmp_path, {"pages": 2}, keywords=["frontend", "full stack"])
    jobs = [j for p in src.pages(1, 3) for j in p.jobs]
    assert src.http.urls[0] == (
        "https://jobicy.com/api/jobs?count=100&geo=usa&industry=engineering&tag=frontend%2Cfull+stack"
    )
    assert "cursor=abc" in src.http.urls[1] and len(src.http.urls) == 2
    assert [j["id"] for j in jobs] == []  # neither title has the keywords


def test_any_level_is_left_blank(tmp_path):
    src = make(tmp_path, location="any")
    jobs = next(iter(src.pages(1, 1))).jobs
    assert {j["id"]: j["level"] for j in jobs} == {"jobicy:7": "Senior", "jobicy:9": ""}
