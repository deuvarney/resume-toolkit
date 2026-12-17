"""rtk-render-docx: a Word file with the resume's text, in order."""

import importlib.util
from pathlib import Path

import docx

from rtk_documents import parse_letter, parse_resume
from rtk_render_docx import Docx

_spec = importlib.util.spec_from_file_location(
    "doc_fixtures", Path(__file__).resolve().parents[2] / "documents" / "tests" / "fixtures.py"
)
fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fx)


def test_resume_docx(tmp_path):
    out = tmp_path / "r.docx"
    Docx(None, {}).render(parse_resume(fx.RESUME), tmp_path / "r.html", out)
    text = [p.text for p in docx.Document(out).paragraphs]
    assert text[0] == "Jane Doe | Staff Software Engineer"
    assert "Led a rewrite of the billing UI in React and TypeScript." in text
    assert text.index("SUMMARY") < text.index("EXPERIENCE") < text.index("SKILLS") < text.index("EDUCATION")


def test_letter_docx(tmp_path):
    out = tmp_path / "l.docx"
    Docx(None, {}).render(parse_letter(fx.LETTER), tmp_path / "l.html", out)
    text = "\n".join(p.text for p in docx.Document(out).paragraphs)
    assert "Hiring Manager" in text and "Cut API latency in half." in text
