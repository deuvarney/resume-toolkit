"""rtk-source-himalayas with the network replaced by canned responses (made-up companies and jobs)."""

import datetime as dt
import json

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_himalayas import Himalayas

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


def himalayas_page(url):
    if "page=1" not in url:
        return {"jobs": []}
    return {
        "jobs": [
            {
                "title": "Senior Software Engineer",
                "companyName": "Hooli",
                "companySlug": "hooli",
                "minSalary": 170000,
                "maxSalary": 210000,
                "salaryPeriod": "annual",
                "currency": "USD",
                "seniority": ["Senior"],
                "locationRestrictions": ["United States"],
                "description": BODY,
                "pubDate": int(RECENT.timestamp()),
                "applicationLink": "https://himalayas.app/companies/hooli/jobs/senior-software-engineer?utm_source=x",
                "guid": "https://himalayas.app/companies/hooli/jobs/senior-software-engineer",
            },
            {
                "title": "Senior Software Engineer",
                "companyName": "Hooli",
                "companySlug": "hooli",
                "locationRestrictions": ["Canada"],
                "description": BODY,
                "pubDate": int(RECENT.timestamp()),
                "applicationLink": "https://himalayas.app/companies/hooli/jobs/senior-software-engineer-ca",
                "guid": "https://himalayas.app/companies/hooli/jobs/senior-software-engineer-ca",
            },
        ]
    }


def test_himalayas_contract_search_and_apply_link(tmp_path):
    src = make(Himalayas, tmp_path, {Himalayas.URL: himalayas_page}, keywords=["frontend engineer"])
    jobs = check_source(src, max_pages=5)
    src.use_filters(Filters(keywords=["frontend engineer"]))
    src._http.urls.clear()
    jobs = [j for p in src.pages(1, 5) for j in p.jobs]
    assert [j["id"] for j in jobs] == ["himalayas:hooli:senior-software-engineer"]  # the Canada one isn't US
    j = jobs[0]
    assert j["apply_url"] == j["url"] and "utm_source" in j["url"]  # the supplied link, unchanged
    assert j["salary"] == "170K-210K Annually" and j["level"] == "Senior"
    # the run's keywords go to the site, with the country; an empty page ends that keyword
    assert src._http.urls == [
        "https://himalayas.app/jobs/api/search?q=frontend+engineer&page=1&country=US&sort=recent",
        "https://himalayas.app/jobs/api/search?q=frontend+engineer&page=2&country=US&sort=recent",
    ]


def test_himalayas_uses_its_own_keywords_when_the_run_has_none(tmp_path):
    src = make(Himalayas, tmp_path, {Himalayas.URL: himalayas_page}, {"keywords": ["staff engineer"]})
    assert src.queries() == ["staff engineer"]
