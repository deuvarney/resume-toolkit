"""rtk-source-remoteok with the network replaced by canned responses (made-up companies and jobs)."""

import datetime as dt
import json

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_remoteok import RemoteOK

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


REMOTEOK = [
    {"legal": "API Terms of Service: …"},
    {
        "id": "9001",
        "date": RECENT.isoformat(timespec="seconds"),
        "company": "Initech",
        "position": "Staff Frontend Engineer",
        "tags": ["react", "dev"],
        "location": "Worldwide",
        "salary_min": 160000,
        "salary_max": 200000,
        "description": BODY,
        "url": "https://remoteOK.com/remote-jobs/staff-frontend-engineer-initech-9001",
    },
    {
        "id": "9002",
        "date": OLD.isoformat(timespec="seconds"),
        "company": "Initech",
        "position": "Software Engineer",
        "tags": [],
        "location": "US Only",
        "description": BODY,
        "url": "https://remoteOK.com/remote-jobs/9002",
    },
    {
        "id": "9003",
        "date": RECENT.isoformat(timespec="seconds"),
        "company": "Umbrella",
        "position": "Designer",
        "tags": ["design"],
        "location": "US Only",
        "description": BODY,
        "url": "https://remoteOK.com/remote-jobs/9003",
    },
]


def test_remoteok_contract_days_keywords_and_salary(tmp_path):
    src = make(RemoteOK, tmp_path, {RemoteOK.URL: REMOTEOK}, days=3, keywords=["engineer"])
    jobs = check_source(src, days=3)
    src.use_filters(Filters(days=3, keywords=["engineer"]))
    jobs = next(iter(src.pages(3, 1))).jobs
    # 9002 is 20 days old; 9003 isn't an engineer job
    assert [j["id"] for j in jobs] == ["remoteok:9001"]
    assert jobs[0]["salary"] == "160K-200K Annually" and jobs[0]["is_us"]  # worldwide counts as open to the US
