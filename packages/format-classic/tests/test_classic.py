"""rtk-format-classic: the page HTML (fictional resume and letter)."""

import importlib.util
from pathlib import Path

from rtk_documents import parse_letter, parse_resume
from rtk_format_classic import ClassicLetter, ClassicResume, role_head

_spec = importlib.util.spec_from_file_location(
    "doc_fixtures", Path(__file__).resolve().parents[2] / "documents" / "tests" / "fixtures.py"
)
fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fx)


def test_resume_page():
    out = ClassicResume(None, {}).build_html(parse_resume(fx.RESUME))
    assert "<title>Jane Doe — Resume</title>" in out
    assert '<h1>Jane Doe<span class="sep">|</span><span class="role">Staff Software Engineer</span></h1>' in out
    assert "web products &amp; the APIs" in out
    assert '<div class="role-head"><b>Acme Corp | Remote</b> <i>- Staff Software Engineer</i></div>' in out
    assert '<div class="dates">JANUARY 2020 - CURRENT</div>' in out
    assert "<li><b>Frontend</b>: React | TypeScript | CSS</li>" in out


def test_role_head_without_title():
    assert role_head("Example University") == '<div class="role-head"><b>Example University</b></div>'


def test_letter_page():
    out = ClassicLetter(None, {}).build_html(parse_letter(fx.LETTER))
    assert '<p class="date">12th November 2026</p>' in out
    assert '<p class="to"><b>Hiring Manager</b><br>Acme Corp</p>' in out
    assert "<ul><li>Led a rewrite of the billing UI.</li><li>Cut API latency in half.</li></ul>" in out
    assert '<p class="signoff">Sincerely,</p>' in out and '<p class="signname">Jane Doe</p>' in out


def test_budgets_are_settings():
    assert ClassicResume(None, {"summary_chars": 400}).settings["summary_chars"] == 400
    assert ClassicResume(None, {}).settings["bullets_per_role"] == [5, 4, 2]
