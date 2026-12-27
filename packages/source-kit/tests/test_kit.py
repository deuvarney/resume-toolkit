"""rtk-source-kit's shared helpers (made-up inputs)."""

import datetime as dt

import pytest

from rtk_core.api import Filters
from rtk_core.testing import check_source, sandbox
from rtk_source_kit import (
    FeedSource,
    description_lines,
    is_us,
    parse_epoch,
    parse_iso,
    places,
    salary_text,
    workplace,
)


@pytest.mark.parametrize(
    "location, us",
    [("USA", True), ("Worldwide", True), ("US Only", True), ("Europe, EMEA", False), ("Canada", False)],
)
def test_is_us(location, us):
    assert is_us(location) is us


def test_salary_text():
    assert salary_text(120000, 150000) == "120K-150K Annually"
    assert salary_text(0, 0) == "" and salary_text(50, 60, "hourly") == ""


def test_is_us_worldwide_is_optional():
    assert is_us("Worldwide") and not is_us("Worldwide", worldwide=False)


def test_workplace_and_description_lines():
    assert workplace("Remote - US") == "Remote" and workplace("NYC (Hybrid)") == "Hybrid" and workplace("") == ""
    assert description_lines("<h3>Requirements</h3><ul><li>Go</li></ul>") == ["## Requirements", "• Go"]


def test_parse_times():
    assert parse_iso("2026-12-01T09:00:00").tzinfo is not None and parse_iso("nope") is None
    assert parse_epoch("1797552058").year >= 2026 and parse_epoch(None) is None


class Tiny(FeedSource):
    name = "tiny"
    description = "a made-up feed"
    terms = "made-up terms"
    min_delay = 5.0
    min_cache_hours = 2.0

    def pages(self, days, max_pages):
        from rtk_core.api import Page

        now = dt.datetime.now(dt.UTC)
        jobs = [
            self.job(1, "Software Engineer", "Acme", "https://feed.example/1", "USA", now, html="<p>Hi</p>"),
            self.job(2, "Engineer", "Acme", "https://feed.example/2", "Canada", now, html="<p>Hi</p>"),
            self.job(3, "Engineer", "Acme", "https://feed.example/3", "USA", now - dt.timedelta(days=9)),
        ]
        yield Page(
            1, 1, [j for j in jobs if self.keep(j, now if j["id"] != "tiny:3" else now - dt.timedelta(days=9), [])]
        )


def test_feed_source_floors_filters_and_contract(tmp_path):
    src = Tiny(sandbox(tmp_path), {"delay_seconds": [0, 0], "cache_hours": 0})
    assert src.delay == (5.0, 5.0) and src.cache_hours == 2.0
    assert [j["id"] for j in check_source(src)] == ["tiny:1"]  # Canada isn't US; job 3 is too old
    src.use_filters(Filters(location="any", days=0))
    assert [j["id"] for j in next(iter(src.pages(1, 1))).jobs] == ["tiny:1", "tiny:2", "tiny:3"]


def test_places_read_each_place_once():
    """#19: a job's places as the us_location check reads them."""
    assert places(["Austin, TX", " Toronto,  Canada ", "Austin, TX", ""]) == [
        {"name": "Austin, TX", "us": True},
        {"name": "Toronto, Canada", "us": False},
    ]
    assert places(None) == []


@pytest.mark.parametrize(
    "location, us",
    [
        ("Berlin, DE", False),  # Germany, not Delaware (#84)
        ("Bangalore, IN", False),  # India, not Indiana
        ("Bengaluru, KA", False),
        ("Milan, MI", False),  # Milan's province code, not Michigan
        ("Toronto, CA", False),
        ("Remote - Americas (LATAM)", False),
        ("Remote - South America", False),
        ("Remote - US or LATAM", True),  # the US is named
        ("Ann Arbor, MI", True),
        ("Detroit, MI", True),
        ("Indianapolis, IN", True),
        ("Wilmington, DE", True),
        ("Paris, TX", True),  # a US Paris with its state
        ("Remote - Americas", True),
        ("Berlin, DE or New York, USA", True),
    ],
)
def test_is_us_reads_foreign_cities_and_latam(location, us):
    assert is_us(location) is us
