"""Tests for the template source, with the network replaced by a canned feed.
Run from the toolkit repo: uv run pytest examples/source-template/tests"""

import datetime as dt
import json

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_example import ExampleBoard

NOW = dt.datetime.now(dt.UTC)


class FakeHttp:
    def __init__(self):
        self.urls = []

    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        jobs = [
            {
                "id": 7,
                "title": "Senior Software Engineer",
                "company": "Acme",
                "location": "Remote - US",
                "remote": True,
                "posted_at": (NOW - dt.timedelta(hours=3)).isoformat(),
                "url": "https://jobs.example.com/jobs/7",
                "salary_min": 150000,
                "salary_max": 180000,
                "tags": ["react", "typescript"],
                "description_html": "<h3>Requirements</h3><ul><li>React</li></ul>",
            },
            {
                "id": 8,
                "title": "Software Engineer",
                "company": "Acme",
                "location": "Remote - US",
                "remote": True,
                "posted_at": (NOW - dt.timedelta(days=9)).isoformat(),
                "url": "https://jobs.example.com/jobs/8",
            },
        ]
        return 200, json.dumps({"jobs": jobs if "page=1" in url else [], "next_page": None})


def board(tmp_path):
    src = ExampleBoard(sandbox(tmp_path), {})
    src._http = FakeHttp()
    return src


def test_meets_the_source_contract(tmp_path):
    jobs = check_source(board(tmp_path))
    assert [j["id"] for j in jobs] == ["example_board:7"]  # job 8 is older than the 1-day window


def test_uses_the_runs_keywords_and_location(tmp_path):
    src = board(tmp_path)
    src.use_filters(Filters(keywords=["frontend engineer"], location="us"))
    list(src.pages(1, 5))
    assert src.http.urls == ["https://jobs.example.com/api/jobs?page=1&q=frontend+engineer&country=US"]


def test_pacing_floor(tmp_path):
    assert ExampleBoard(sandbox(tmp_path), {"delay_seconds": [0, 0]}).delay[0] >= ExampleBoard.MIN_DELAY
