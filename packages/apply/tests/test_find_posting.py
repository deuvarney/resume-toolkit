"""Finding a picked role on the company's public board when its link doesn't lead there. No requests."""

import pytest

from rtk_apply import cli

JOBS = [{"id": "1", "title": "Staff Engineer (Remote)"}, {"id": "2", "title": "Staff Engineer, Data"}]


@pytest.mark.parametrize("title, found", [("Staff Engineer", "1"), ("Engineer", None), ("Designer", None)])
def test_only_a_single_clear_match_is_picked(monkeypatch, title, found):
    monkeypatch.setattr(cli, "find_board", lambda http, company: ("ashby", "acme", JOBS))
    job = cli.find_posting(None, "Acme", title)[2]
    assert (job["id"] if job else None) == found


SEVERAL = [
    {"id": "1", "title": "Staff Engineer", "location": "London", "updated": "2026-12-01"},
    {"id": "2", "title": "Staff Engineer", "location": "New York", "updated": "2026-06-01"},
    {"id": "3", "title": "Staff Engineer", "location": "New York", "updated": "2026-12-02"},
    {"id": "4", "title": "Staff Engineer, Data", "location": "Austin", "updated": "2026-12-01"},
    {"id": "5", "title": "Staff Engineer, Web", "location": "Denver", "updated": "2026-06-01"},
]


def test_of_several_the_best_fit_is_taken_and_the_rest_are_listed(monkeypatch):
    monkeypatch.setattr(cli, "find_board", lambda http, company: ("ashby", "acme", SEVERAL))
    got = cli.find_posting(None, "Acme", "Staff Engineer", "New York, NY", "2026-12-01")
    assert got[2]["id"] == "3" and [o["url"][-2:] for o in got[4]] == ["/2", "/1"]


def test_a_close_title_needs_to_fit_clearly_better(monkeypatch):
    monkeypatch.setattr(cli, "find_board", lambda http, company: ("ashby", "acme", SEVERAL[3:]))
    assert cli.find_posting(None, "Acme", "Staff Engineer", "Austin", "")[2]["id"] == "4"
    assert cli.find_posting(None, "Acme", "Staff Engineer", "Boston", "")[2] is None
