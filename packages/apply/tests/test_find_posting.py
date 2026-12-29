"""Finding a picked role on the company's public board when its link doesn't lead there. No requests."""

import pytest

from rtk_apply import cli

JOBS = [{"id": "1", "title": "Staff Engineer (Remote)"}, {"id": "2", "title": "Staff Engineer, Data"}]


@pytest.mark.parametrize("title, found", [("Staff Engineer", "1"), ("Engineer", None), ("Designer", None)])
def test_only_a_single_clear_match_is_picked(monkeypatch, title, found):
    monkeypatch.setattr(cli, "find_board", lambda http, company: ("ashby", "acme", JOBS))
    job = cli.find_posting(None, "Acme", title)[2]
    assert (job["id"] if job else None) == found
