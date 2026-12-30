"""Role focus: your own kinds of role, favored or avoided, in any field. Made-up data only."""

import pytest

from rtk_core.plugins import PluginError
from rtk_core.testing import sandbox
from rtk_scoring import RoleFocus

BACKEND = {"name": "Backend", "words": ["backend", "server side"], "offset": ["full stack", "frontend"], "points": -6}
PEDIATRIC = {"name": "Pediatrics", "words": ["pediatric", "children's ward"], "points": 8}


def score(tmp_path, title, description="", focuses=(BACKEND, PEDIATRIC)):
    plugin = RoleFocus(sandbox(tmp_path), {"focuses": list(focuses), "min_mentions": 3})
    return plugin.score({"title": title, "description": description}, {})


@pytest.mark.parametrize(
    "title, description, expected",
    [
        ("Backend Engineer", "", -6),
        ("Back-end Engineer", "", 0),  # not one of the words given
        ("Server-Side Developer", "", -6),  # a hyphen and a space are the same
        ("Full-Stack Engineer (Backend)", "Backend APIs, backend jobs, backend queues.", 0),  # wider than that
        ("Software Engineer", "Backend services, backend queues, backend jobs.", -6),
        ("Software Engineer", "Backend services with a frontend. Frontend work. Full stack.", 0),
        ("Pediatric Nurse", "", 8),
        ("Registered Nurse", "Our pediatric unit: pediatric care on a pediatric floor.", 8),
        ("Registered Nurse", "One pediatric rotation.", 0),
    ],
)
def test_a_job_is_scored_by_the_focus_it_shows(tmp_path, title, description, expected):
    points, why = score(tmp_path, title, description)
    assert points == expected and len(why) == (1 if expected else 0)


def test_the_reason_says_which_way_and_why(tmp_path):
    assert score(tmp_path, "Backend Engineer")[1] == ["−6 Backend focus (title says “Backend”)"]
    assert score(tmp_path, "Pediatric Nurse")[1] == ["+8 Pediatrics focus (title says “Pediatric”)"]


def test_nothing_is_scored_until_you_add_a_focus(tmp_path):
    assert score(tmp_path, "Backend Engineer", focuses=()) == (0, [])


@pytest.mark.parametrize(
    "bad", [{"name": "x"}, {"name": "x", "words": [], "points": 1}, {"name": "x", "words": ["a"], "points": "2"}, "x"]
)
def test_a_broken_entry_is_named(tmp_path, bad):
    with pytest.raises(PluginError, match="role_focus"):
        score(tmp_path, "Engineer", focuses=[bad])
