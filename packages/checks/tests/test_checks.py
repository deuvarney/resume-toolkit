"""rtk-checks with the SAMPLE settings (examples/user/toolkit.toml)."""

import pytest

from rtk_checks import Stack, Title, USLocation
from rtk_core.api import DROP, NON_US, empty_check
from rtk_core.plugins import PluginError
from rtk_core.testing import sandbox, settings


@pytest.fixture
def title(tmp_path):
    return Title(sandbox(tmp_path), settings("title"))


@pytest.fixture
def stack(tmp_path):
    return Stack(sandbox(tmp_path), settings("stack"))


@pytest.mark.parametrize(
    "t, ok",
    [
        ("Senior Software Engineer", True),
        ("Staff Frontend Engineer", True),
        ("Full Stack Developer", True),
        ("Senior Product Engineer", True),
        ("Software Engineer II", True),
        ("Software Engineer I", False),
        ("Software Engineering Manager", False),
        ("Senior Data Engineer", False),
        ("QA Software Engineer", False),
        ("Senior iOS Software Engineer", False),
        ("Machine Learning Software Engineer", False),
        ("Software Engineer Intern", False),
    ],
)
def test_title_filter(title, t, ok):
    assert title.ok(t) is ok
    assert title.prefilter({"title": t}) == (None if ok else DROP)


@pytest.mark.parametrize(
    "t, hits",
    [
        ("Senior Software Engineer", []),
        ("Senior Go Engineer", ["Go"]),
        ("Staff C++ Software Engineer", ["C++"]),
        ("Senior Go/Python Engineer", []),  # names one of my_languages: the description decides
        ("Kotlin & Swift Engineer", ["Kotlin", "Swift"]),
    ],
)
def test_title_dealbreakers(stack, t, hits):
    assert sorted(stack.title_dealbreakers(t)) == sorted(hits)
    expected = ("reject", stack.title_dealbreakers(t), f"In the title: {t}") if hits else None
    assert stack.prefilter({"title": t}) == expected


@pytest.mark.parametrize(
    "location, us",
    [
        ("Remote, USA", True),
        ("New York, NY, US", True),
        ("United States", True),
        ("U.S.", True),
        ("3 Locations", True),
        ("", True),
        ("Toronto, ON, CAN", False),
        ("London, GBR", False),
    ],
)
def test_us_location(tmp_path, location, us):
    c = USLocation(sandbox(tmp_path), settings("us_location"))
    assert c.prefilter({"location": location}) == (None if us else NON_US)


def test_source_can_say_us_directly(tmp_path):
    c = USLocation(sandbox(tmp_path), settings("us_location"))
    assert c.prefilter({"location": "Austin, TX", "is_us": True}) is None
    assert c.prefilter({"location": "Remote, USA", "is_us": False}) == NON_US


def test_required_lines(stack):
    lines = [
        "## About Us",
        "We do things.",
        "## Requirements",
        "• 5+ years of Python",
        "• Go experience",
        "## Nice to have",
        "• Kotlin",
    ]
    assert stack.required_lines(lines) == ["• 5+ years of Python", "• Go experience"]
    assert stack.required_lines(["We use Python.", "And Go."]) is None


def run(stack, *required, other=()):
    job = {"title": "Senior Software Engineer", "check": empty_check()}
    stack.check(job, ["## About", "We are a company.", *other, "## Requirements", *required])
    stack.after_checks(job)
    return job


def test_required_dealbreaker_blocks(stack):
    j = run(stack, "• 5+ years of Go")
    assert j["check"]["blockers"] == [(["Go"], "5+ years of Go")] and j["check"]["has_required_section"]
    assert "less_preferred" not in j  # rejected jobs aren't sorted further


@pytest.mark.parametrize(
    "line, reason",
    [
        ("• Experience with Python or Go", "named alongside a language you have"),
        ("• Rust is a plus", "marked optional on a required list"),
    ],
)
def test_dealbreakers_that_only_warn(stack, line, reason):
    c = run(stack, line)["check"]
    assert c["blockers"] == [] and [s[2] for s in c["soft"]] == [reason]


def test_no_required_section_only_warns(stack):
    job = {"title": "x", "check": empty_check()}
    stack.check(job, ["We are a company.", "Our stack includes PHP."])
    c = job["check"]
    assert c["has_required_section"] is False and c["blockers"] == []
    assert [(s[0], s[2]) for s in c["soft"]] == [(["PHP"], "mentioned, but no clear required section")]


def test_go_to_is_not_go(stack):
    assert run(stack, "• You are the Go-to engineer for the team")["check"]["blockers"] == []


def test_dealbreaker_outside_required_section_is_ignored(stack):
    c = run(stack, "• 5+ years of Python", other=["## Nice to have", "• Kotlin"])["check"]
    assert c["blockers"] == [] and c["soft"] == []


def test_flags(stack):
    assert run(stack, "• Kafka experience", "• AWS, Azure, or GCP")["check"]["flags"] == ["Kafka"]


def test_less_preferred(stack):
    j = run(stack, "• Strong Java skills")
    assert j["check"]["less_preferred"] == [(["Java"], "Strong Java skills")]
    assert j["less_preferred"] == ["Java required: “Strong Java skills”"]


def test_annotate_lacking_skills(stack):
    view = {"skills": ["React", "Golang", "Kotlin"]}
    stack.annotate(view, {"top_skills": "React, Golang, Kotlin"})
    assert view["lacking_skills"] == ["Golang", "Kotlin"] and view["lacking_stacks"] == ["Go", "Kotlin"]


def test_bad_settings_are_reported(tmp_path):
    with pytest.raises(PluginError, match="reject_on_title names"):
        Stack(sandbox(tmp_path), {**settings("stack"), "reject_on_title": ["Cobol"]})
    with pytest.raises(PluginError, match="needs area_words"):
        Title(sandbox(tmp_path), {})


PERM_AD = """Software Developer (Acme, Inc.; Springfield, Oregon): Build web features with React.
## Experience Requirements
: Five (5) years of experience in the position offered or related occupation.
Bachelor's degree or foreign equivalent in Computer Science. Any interested applicant may apply. #LI-DNI
Salary: $150,000.00 per year"""

ORDINARY = """Senior Software Engineer at Acme. Build React apps with TypeScript.
Requirements: five (5) years of experience; a Bachelor's degree or foreign equivalent.
Salary: $150,000.00 - $180,000.00"""


@pytest.mark.parametrize(
    "title, text, level",
    [
        ("Software Developer", PERM_AD, "likely"),
        ("Senior Software Engineer", ORDINARY, None),  # common wording alone isn't enough
        (
            "Engineer (Multiple Positions)",
            "In the alternative, the employer will accept a Master's degree.",
            "possible",
        ),
    ],
)
def test_labor_cert(tmp_path, title, text, level):
    from rtk_checks import LaborCert

    lc = LaborCert(sandbox(tmp_path), {})
    got = lc.assess(title, text)
    assert (got or {}).get("level") == level
    job = {"title": title}
    lc.check(job, text.splitlines())
    view = {"title": title, "description": text}
    lc.annotate(view, job)
    assert view["labor_cert"] == job["labor_cert"] == got


def test_us_location_reads_the_places_when_the_source_gives_them(tmp_path):
    """#19: "8 Locations" decides nothing once the places are known."""
    c = USLocation(sandbox(tmp_path), settings("us_location"))
    abroad = [{"name": "Toronto, Canada", "us": False}, {"name": "London, UK", "us": False}]
    mixed = abroad + [{"name": "Austin, TX", "us": True}]
    assert c.prefilter({"location": "2 Locations", "locations": abroad}) == NON_US
    assert c.prefilter({"location": "3 Locations", "locations": mixed}) is None  # any US place counts
    assert c.prefilter({"location": "2 Locations"}) is None  # places unknown: the count still passes
    # plain names from a source that didn't read them: the US patterns, minus the count one
    assert c.prefilter({"location": "", "locations": ["Berlin", "Remote, USA"]}) is None
    assert c.prefilter({"location": "", "locations": ["Berlin", "Paris"]}) == NON_US
    strict = USLocation(sandbox(tmp_path), {**settings("us_location"), "require": "all"})
    assert strict.prefilter({"location": "3 Locations", "locations": mixed}) == NON_US


def test_us_location_require_must_be_any_or_all(tmp_path):
    with pytest.raises(PluginError):
        USLocation(sandbox(tmp_path), {**settings("us_location"), "require": "most"})
