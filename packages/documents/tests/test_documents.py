"""rtk-documents: parsing, the resume checker, the Markdown copy."""

import importlib.util
from pathlib import Path

import pytest

from rtk_documents import is_cover_letter, is_date, parse_letter, parse_resume
from rtk_documents.linters import Length, OpeningVerbs, Structure, Tails, Wording, lengths
from rtk_documents.renderers import Markdown

_spec = importlib.util.spec_from_file_location("doc_fixtures", Path(__file__).with_name("fixtures.py"))
fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fx)


def test_parse_resume():
    r = parse_resume(fx.RESUME)
    assert (r.name, r.role) == ("Jane Doe", "Staff Software Engineer")
    assert [(x.head.split("|")[0].strip(), x.dates, len(x.bullets)) for x in r.roles] == [
        ("Acme Corp", "JANUARY 2020 - CURRENT", 2),
        ("Example Inc", "MARCH 2014 - DECEMBER 2019", 1),
    ]
    assert len(r.skills) == 2 and r.education == ["Example University - BS Computer Science"]


@pytest.mark.parametrize(
    "line, ok",
    [
        ("JANUARY 2020 - CURRENT", True),
        ("MARCH 2014 - DECEMBER 2019", True),
        ("AUGUST 2025 - PRESENT", True),
        ("January 2020 - Current", False),
        ("Acme Corp | Remote - Staff Software Engineer", False),
    ],
)
def test_is_date(line, ok):
    assert is_date(line) is ok


def test_cover_letter_detection():
    assert is_cover_letter(Path("CoverLetter_Acme.txt"), fx.LETTER)
    assert is_cover_letter(Path("letter.txt"), fx.LETTER)  # first line has no "| title"
    assert not is_cover_letter(Path("Resume_Acme.txt"), fx.RESUME)
    assert len(parse_letter(fx.LETTER).blocks) == 7


# --------------------------------------------------------------- the checker
class Fmt:
    settings = {"bullets_per_role": [2, 1], "bullet_chars": [220, 200], "skills_lines": 2}


def lint(cls, text, fmt=None, **settings):
    return cls(None, settings).lint(parse_resume(text), fmt or Fmt())


def test_clean_resume_passes_every_linter():
    for cls in (Structure, Length, Wording, OpeningVerbs, Tails):
        assert lint(cls, fx.RESUME) == [], cls.name


def test_structure_counts_against_the_format():
    issues = lint(
        Structure, fx.RESUME, type("F", (), {"settings": {"bullets_per_role": [5, 4, 2], "skills_lines": 6}})()
    )
    assert {i.where for i in issues} == {"EXPERIENCE", "SKILLS"}


def test_length_budgets():
    long_bullet = "➢ " + "Built " + "x" * 400  # over the 3-line limit (330)
    text = fx.RESUME.replace("➢ Led a rewrite of the billing UI in React and TypeScript.", long_bullet)
    msgs = [i.message for i in lint(Length, text)]
    assert any("budget 220" in m for m in msgs)
    rows = {w: (n, lim) for w, n, lim in lengths(parse_resume(fx.RESUME), Fmt())}
    assert rows["Acme Corp bullet 1"][1] == 220 and "whole resume" in rows


def test_three_line_bullet_allowed_with_a_one_liner():
    text = fx.RESUME.replace("➢ Led a rewrite of the billing UI in React and TypeScript.", "➢ Led " + "y" * 300)
    assert lint(Length, text) == []  # bullet 2 fits on one line


def test_wording_and_shared_credit():
    text = fx.RESUME.replace("Cut API latency", "Helped with a robust cache that cut API latency")
    rules = {i.message.split(":")[0] for i in lint(Wording, text)}
    assert rules == {"filler word", "shared-credit wording"}


def test_opening_verbs_vary():
    text = fx.RESUME.replace("➢ Cut API latency", "➢ Led API latency work")
    assert [i.where for i in lint(OpeningVerbs, text)] == ["Acme Corp bullet 2"]


def test_short_tail_is_flagged():
    words = ("word " * 22).strip()  # 22 x 5 chars, then a 2-word tail
    text = fx.RESUME.replace("➢ Led a rewrite of the billing UI in React and TypeScript.", f"➢ Led {words} final bit")
    assert any("last line is just" in i.message for i in lint(Tails, text))


# ------------------------------------------------------------ markdown copy
def test_markdown_copy(tmp_path):
    out = tmp_path / "r.md"
    Markdown(None, {}).render(parse_resume(fx.RESUME), tmp_path / "r.html", out)
    md = out.read_text()
    assert md.startswith("# Jane Doe | Staff Software Engineer\n")
    assert "### Acme Corp | Remote - Staff Software Engineer\n**JANUARY 2020 - CURRENT**" in md
    assert "- Led a rewrite of the billing UI in React and TypeScript." in md and "- Frontend: React" in md
    assert (
        Markdown(None, {}).render(parse_letter(fx.LETTER), tmp_path / "l.html", tmp_path / "l.md")
        == "skipped (resumes only)"
    )
