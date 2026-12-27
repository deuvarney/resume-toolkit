"""rtk-source-boards with the network replaced by canned feed responses."""

import json

import pytest

from rtk_core.plugins import PluginError
from rtk_core.testing import check_source, sandbox
from rtk_source_boards import Boards, description_lines, is_us


class FakeHttp:
    """Answers like the public feeds do (made-up companies and jobs)."""

    def __init__(self):
        self.urls = []

    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        if url.endswith("/boards/acme/jobs"):
            return 200, json.dumps(
                {
                    "jobs": [
                        {
                            "id": 11,
                            "title": "Senior Software Engineer",
                            "location": {"name": "Remote - US"},
                            "updated_at": "2026-12-15T10:00:00-05:00",
                            "absolute_url": "https://acme.example/jobs/11",
                        },
                        {"id": 12, "title": "Senior Software Engineer", "location": {"name": "Toronto, Canada"}},
                    ]
                }
            )
        if "/boards/acme/jobs/11" in url:
            return 200, json.dumps(
                {
                    "title": "Senior Software Engineer",
                    "absolute_url": "https://acme.example/jobs/11",
                    "offices": [{"location": "Toronto, Canada"}, {"location": "London, UK"}],
                    "content": "&lt;h3&gt;Requirements&lt;/h3&gt;&lt;ul&gt;&lt;li&gt;5+ years of Go&lt;/li&gt;&lt;/ul&gt;",
                }
            )
        return 404, ""


@pytest.fixture
def boards(tmp_path):
    b = Boards(
        sandbox(tmp_path), {"boards": ["greenhouse:acme", "greenhouse:gone"], "names": {"greenhouse:acme": "Acme"}}
    )
    b._http = FakeHttp()
    return b


def test_pages_map_jobs_and_report_missing_boards(boards):
    errors = []
    boards.ctx.on_error = lambda msg, exc=None: errors.append(msg)
    pages = list(boards.pages(1, 10))
    jobs = pages[0].jobs
    assert [j["id"] for j in jobs] == ["greenhouse:acme:11", "greenhouse:acme:12"]
    assert jobs[0]["company"] == "Acme" and jobs[0]["url"] == "https://acme.example/jobs/11"
    assert (jobs[0]["is_us"], jobs[1]["is_us"]) == (True, False) and jobs[0]["workplace"] == "Remote"
    assert jobs[0]["posted"].endswith("Ago")
    assert errors == ["greenhouse:gone: board not found (renamed or closed?)"]


def test_details_keep_headings_for_the_stack_check(boards):
    job = next(iter(boards.pages(1, 1))).jobs[0]
    lines, info = boards.details(job)
    assert lines == ["## Requirements", "• 5+ years of Go"] and info["apply_url"] == "https://acme.example/jobs/11"
    # the job page's offices come back as places (#19), read for the US check
    assert info["locations"] == [{"name": "Toronto, Canada", "us": False}, {"name": "London, UK", "us": False}]


@pytest.mark.parametrize(
    "loc, us",
    [
        ("Remote - US", True),
        ("San Francisco, CA", True),
        ("New York", True),
        ("Remote", True),
        ("", True),
        ("Toronto, Canada", False),
        ("London, UK", False),
        ("Remote - EMEA", False),
        ("United States or Canada", True),
    ],
)
def test_is_us(loc, us):
    assert is_us(loc) is us


def test_description_lines():
    assert description_lines("<p>Hi</p><strong>About you:</strong><ul><li>A</li></ul>") == [
        "Hi",
        "## About you:",
        "• A",
    ]


def test_bad_board_setting(tmp_path):
    with pytest.raises(PluginError, match="platform one of"):
        Boards(sandbox(tmp_path), {"boards": ["workday:acme"]})


@pytest.mark.parametrize(
    "loc, kind, expected",
    [
        ("Honolulu, HI onsite", "", "In-Office"),
        ("New York, NY", "hybrid", "Hybrid"),
        ("Remote - US", "", "Remote"),
        ("Palo Alto, CA", "", ""),
        ("Denver, CO In Office", "", "In-Office"),
    ],
)
def test_workplace_from_location_text(loc, kind, expected):
    from rtk_source_boards import workplace

    assert workplace(loc, kind) == expected


def test_us_metro_names_count_as_us():
    assert is_us("Remote - SF Bay Area") and is_us("NYC (hybrid)")


class LeverHttp(FakeHttp):
    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        if "api.lever.co/v0/postings/acme" in url:
            return 200, json.dumps(
                [
                    {
                        "id": "l1",
                        "text": "Senior Software Engineer",
                        "workplaceType": "onsite",
                        "categories": {"location": "Austin, TX"},
                        "description": "<p>Intro</p>",
                        "lists": [{"text": "What We Require", "content": "<li>5+ years of Go</li>"}],
                        "additional": "",
                    }
                ]
            )
        return 404, ""


def test_lever_keeps_headings_without_another_request(tmp_path):
    b = Boards(sandbox(tmp_path), {"boards": ["lever:acme"]})
    b._http = LeverHttp()
    job = next(iter(b.pages(1, 1))).jobs[0]
    assert job["workplace"] == "In-Office" and job["is_us"] is True
    sent = len(b._http.urls)
    lines, _ = b.details(job)
    assert lines == ["Intro", "## What We Require", "• 5+ years of Go"]
    assert len(b._http.urls) == sent  # the listing already had the posting


def test_meets_the_source_contract(boards):
    boards.ctx.on_error = lambda msg, exc=None: None  # the missing board is reported, not fatal
    assert [j["id"] for j in check_source(boards, max_details=1)] == ["greenhouse:acme:11", "greenhouse:acme:12"]
