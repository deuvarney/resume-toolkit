"""resume-render / resume-lint in-process, with the sample config and no Chrome
(html + markdown renderers only)."""

import importlib.util
from pathlib import Path

import pytest

from rtk_core.paths import HOME_ENV
from rtk_core.testing import REPO
from rtk_documents import cli

_spec = importlib.util.spec_from_file_location("doc_fixtures", Path(__file__).with_name("fixtures.py"))
fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fx)


@pytest.fixture(autouse=True)
def sample_home(monkeypatch):
    monkeypatch.setenv(HOME_ENV, str(REPO / "examples" / "user"))  # the sample config, not yours


def test_render_writes_and_lints(tmp_path, capsys):
    src = tmp_path / "Resume_Test.txt"
    src.write_text(fx.RESUME)
    code = cli.render_main([str(src), "-o", str(tmp_path / "out"), "--renderers", "html,markdown"])
    out = capsys.readouterr().out
    assert (tmp_path / "out" / "Resume_Test.html").exists() and (tmp_path / "out" / "Resume_Test.md").exists()
    assert "lengths (chars / budget):" in out
    assert code == 1 and "[structure]" in out  # the fixture has 2+1 bullets, the classic format wants 5/4/2


def test_render_letter_without_html_renderer(tmp_path, capsys):
    src = tmp_path / "CoverLetter_Test.txt"
    src.write_text(fx.LETTER)
    assert cli.render_main([str(src), "-o", str(tmp_path), "--renderers", "markdown"]) == 0
    assert "skipped (resumes only)" in capsys.readouterr().out
    assert not (tmp_path / "CoverLetter_Test.html").exists()  # page went to a temp file


def test_render_rejects_wrong_format_and_unknown_renderer(tmp_path):
    src = tmp_path / "Resume_Test.txt"
    src.write_text(fx.RESUME)
    with pytest.raises(SystemExit, match="for letters"):
        cli.render_main([str(src), "--format", "classic_letter"])
    with pytest.raises(SystemExit, match="no renderer plugin named"):
        cli.render_main([str(src), "--renderers", "nope"])


def test_lint_main(tmp_path, capsys):
    good = REPO / "examples" / "user" / "base" / "Resume_Base.txt"
    assert cli.lint_main([str(good)]) == 0 and "lint: no issues" in capsys.readouterr().out
    letter = tmp_path / "CoverLetter_X.txt"
    letter.write_text(fx.LETTER)
    with pytest.raises(SystemExit, match="cover letter"):
        cli.lint_main([str(letter)])
