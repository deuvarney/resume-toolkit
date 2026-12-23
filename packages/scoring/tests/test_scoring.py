"""rtk-scoring with the SAMPLE settings. Each scorer alone, then the applied chip."""

import datetime as dt

import pytest

from rtk_core.testing import sandbox, settings
from rtk_scoring import (
    Applied,
    BackendFocus,
    Freshness,
    Industry,
    Level,
    Remote,
    RequiredSection,
    Salary,
    Skills,
    TitleBonus,
    Warnings,
)


def view(**over):
    v = {
        "title": "Senior Software Engineer",
        "salary_high": 200000,
        "skills": ["React", "Go"],
        "industries": [],
        "workplace": "Remote",
        "age_minutes": 2880,
        "warnings": [],
        "lacking_skills": [],
        "applied": None,
        "has_required_section": True,
        "status": "match",
    }
    v.update(over)
    return v


def pts(cls, tmp_path, v, name=None):
    return cls(sandbox(tmp_path), settings(name or cls.name)).score(v, {})


def test_salary(tmp_path):
    assert pts(Salary, tmp_path, view(salary_high=150000)) == (15.0, ["+15 salary (up to 150K)"])
    assert pts(Salary, tmp_path, view(salary_high=900000))[0] == 30  # capped
    assert pts(Salary, tmp_path, view(salary_high=0)) == (12, ["+12 salary not listed (neutral)"])


def test_skills(tmp_path):
    assert pts(Skills, tmp_path, view(skills=["React", "Typescript", "Go"]))[0] == 12
    assert pts(Skills, tmp_path, view(skills=["Go"])) == (0, ["+0 none of your stack in top skills"])


def test_skills_marks_yours_on_the_card(tmp_path):
    v = view(skills=["React", "Go", "Typescript"])
    Skills(sandbox(tmp_path), settings("skills")).annotate(v, {})
    assert v["my_skills"] == ["React", "Typescript"]


@pytest.mark.parametrize("title, points", [("Staff Engineer", 15), ("Senior Engineer", 10), ("Engineer", 3)])
def test_level(tmp_path, title, points):
    assert pts(Level, tmp_path, view(title=title))[0] == points


def test_title_bonus_and_industry(tmp_path):
    assert pts(TitleBonus, tmp_path, view(title="Full Stack Engineer"))[0] == 5
    assert pts(Industry, tmp_path, view(industries=["Fintech", "Retail"])) == (5, ["+5 industry (Fintech)"])
    assert pts(Industry, tmp_path, view(industries=["Retail"])) == (0, [])


@pytest.mark.parametrize("workplace, points", [("Remote", 10), ("Remote or Hybrid", 4), ("", 0)])
def test_remote(tmp_path, workplace, points):
    assert pts(Remote, tmp_path, view(workplace=workplace))[0] == points


def test_freshness(tmp_path):
    assert pts(Freshness, tmp_path, view(age_minutes=120))[0] == 5
    assert pts(Freshness, tmp_path, view(age_minutes=600))[0] == 0


def test_warnings_and_required_section(tmp_path):
    v = view(warnings=[{}, {}], lacking_skills=["Go"])
    assert pts(Warnings, tmp_path, v) == (-12, ["−8 2 warnings", "−4 1 stack you lack in top skills"])
    assert pts(RequiredSection, tmp_path, view(has_required_section=False))[0] == -3


# ------------------------------------------------------------------- applied
@pytest.fixture
def applied(tmp_path):
    ctx = sandbox(tmp_path)
    ref = ctx.paths.home / "reference"
    ref.mkdir()
    today = dt.date.today()
    (ref / "applications.csv").write_text(
        "company,role,salary,applied,updated,status,url\n"
        f"Acme Corp,Senior Engineer,,{(today - dt.timedelta(days=5)).isoformat()},,Pending,https://example.com/job/1\n"
        f"Globex,Staff Engineer,,{(today - dt.timedelta(days=90)).isoformat()},,Pending,\n"
    )
    (ref / "applicant-profile.toml").write_text('[work]\ncurrent_employer = "Initech"\n')
    folders = tmp_path / "apps"
    (folders / "Hooli").mkdir(parents=True)
    (folders / "Hooli" / "resume.pdf").write_text("x")
    (folders / "JDResume_Umbrella.pdf").write_text("x")
    return Applied(ctx, {**settings("applied"), "dirs": [str(folders)], "file_prefix": "JD"})


def test_applied_sources_and_staleness(applied):
    acme = applied.match("Acme, Inc.")
    assert acme["status"] == "Pending" and acme["count"] == 1
    assert applied.match("Globex")["status"] == "Not followed up"  # older than 30 days
    assert applied.match("Hooli") and applied.match("Umbrella")  # folder, prefixed file
    assert applied.match("Initrode") is None


def test_applied_reads_a_link_past_an_old_header(tmp_path):
    ctx = sandbox(tmp_path)
    ref = ctx.paths.home / "reference"
    ref.mkdir()
    (ref / "applications.csv").write_text(
        "company,role,salary,applied,updated,status\nAcme Corp,Engineer,,2026-12-01,,Pending,https://example.com/job/9\n"
    )
    a = Applied(ctx, {**settings("applied"), "dirs": []})
    v = view()
    a.annotate(v, {"company": "Acme Corp", "url": "https://example.com/job/9"})
    assert v["applied"]["this_job"] is True


def test_applied_knows_the_exact_posting_by_url(applied):
    v = view()
    applied.annotate(v, {"company": "Acme Corp", "url": "https://example.com/job/1"})
    assert v["applied"]["this_job"] is True
    applied.annotate(v, {"company": "Acme Corp", "url": "https://example.com/job/2"})
    assert v["applied"]["this_job"] is False


def test_applied_scoring_spares_current_employer(applied, tmp_path):
    applied.settings["current_employer"] = "Acme Corp"
    v = view()
    applied.annotate(v, {"company": "Acme Corp"})
    assert v["applied"]["current"] is True and applied.score(v, {}) == (0, [])
    applied.annotate(v, {"company": "Globex"})
    assert applied.score(v, {})[0] == -10


def test_applied_before_only_counts_recent_applications(applied):
    v = view()
    applied.annotate(v, {"company": "Globex"})  # applied 90 days ago
    assert applied.score(v, {})[0] == -10  # 0 = any age (the default)
    applied.settings["applied_before_months"] = 6
    assert applied.score(v, {})[0] == -10
    applied.settings["applied_before_months"] = 2
    got = applied.score(v, {})
    assert got[0] == 0 and "over 2 months ago" in got[1][0]


def test_current_employer_comes_from_profile(applied):
    assert applied.settings["current_employer"] == "Initech"


@pytest.mark.parametrize(
    "title, description, skills, points",
    [
        ("Senior Backend Engineer", "Build APIs and services in Go. Own our backend.", [], -6),  # backend only
        ("Backend Engineer", "APIs in Python; some React and a little CSS for internal tools.", [], -3),
        ("Senior Backend Engineer", "React, Vue, CSS, HTML, front-end and UI work on our web app.", [], 0),  # mixed
        ("Full Stack Engineer (Backend leaning)", "Backend APIs.", [], -3),  # says it leans backend
        ("Senior Full Stack Engineer (Back End)", "React, Vue, CSS, HTML, front-end and UI work.", [], -3),
        ("Full Stack Engineer", "This is a backend-focused full-stack role. React, CSS, HTML, UI.", [], -3),
        ("Full Stack Engineer", "Our backend and frontend teams; React, CSS, HTML, UI.", [], 0),  # no lean
        ("Frontend Engineer", "Squads include backend focused engineers. React, CSS, HTML, UI.", [], 0),  # a team
        (
            "Full Stack Engineer",
            "Tests with xUnit (back end) and Jasmine (front end). React, CSS, UI.",
            [],
            0,
        ),  # a tool
        ("Senior Software Engineer", "A full-stack (80/20 backend-leaning) role. React, CSS, HTML, UI.", [], -3),
        ("Software Engineer (Backend)", "Build APIs and services in Go.", [], -6),  # lean never softens
        ("Software Engineer", "Our backend team builds backend services. Server-side Java.", [], -3),
        ("Software Engineer", "Backend services with a React frontend and a design system.", ["React"], 0),
        ("Senior Backend Engineer", "", [], -3),  # no saved posting: the title alone, the smaller penalty
        # a neutral title, but the posting says it is hiring a backend engineer
        ("Staff Software Engineer, Platform", "We're hiring a Staff Backend Engineer to own our runtime.", [], -6),
        ("Software Engineer", "Looking for a senior backend engineer. Some React for internal tools, a UI.", [], -3),
        ("Full Stack Engineer", "As a backend engineer you will own our services.", [], -6),  # statement beats title
        # tools lines and the top-skills tags add one frontend mention at most, all together
        (
            "Software Engineer, Platform",
            "We're hiring a Backend Engineer.\nFrontend: React 19, React Router 7, Tailwind, Radix, CSS",
            ["React 19", "React Router 7", "Tailwind", "CSS", "HTML", "Vue"],
            -6,
        ),
        (
            "Software Engineer, Platform",
            "We're hiring a Backend Engineer. You'll also build React UI.\nFrontend: React 19, Tailwind, Radix, CSS",
            ["React 19"],
            -3,
        ),
    ],
)
def test_backend_focus(tmp_path, title, description, skills, points):
    got = pts(BackendFocus, tmp_path, view(title=title, description=description, skills=skills))
    assert got[0] == points and (bool(got[1]) == bool(points))


def test_skills_from_description_when_a_job_has_no_tags(tmp_path):
    from rtk_scoring import Skills

    sk = Skills(sandbox(tmp_path), {"my_skills": ["React", "TypeScript", "AWS"], "skill_points_each": 6})
    v = view(description="You'll build React apps in TypeScript. Nice to have: Go.", skills=[])
    sk.annotate(v, {})
    assert v["skills"] == ["React", "TypeScript"] and v["skills_from"] == "description"
    assert sk.score(v, {}) == (12, ["+12 your stack in the posting: React, TypeScript"])
    tagged = view(description="React and AWS", skills=["Go"])  # tags win when a job has them
    sk.annotate(tagged, {})
    assert tagged["skills"] == ["Go"] and sk.score(tagged, {})[0] == 0
