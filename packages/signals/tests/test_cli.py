"""`company-signals` against the sample files."""

import json

from rtk_core.paths import HOME_ENV
from rtk_core.testing import REPO
from rtk_signals import cli


def test_check_and_company(monkeypatch, capsys):
    monkeypatch.setenv(HOME_ENV, str(REPO / "examples" / "user"))
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "ratings: 2 rows" in out and "example-warn.csv: 2 rows" in out
    cli.main(["--company", "Umbrella Health"])
    assert json.loads(capsys.readouterr().out)["ratings"][0]["source"] == "Glassdoor"


def test_unrated(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    (home / "jobs").mkdir(parents=True)
    (home / "jobs" / "2026-12-16.json").write_text(
        json.dumps({"matches": {"1": {"company": "Umbrella Health"}, "2": {"company": "Newco"}}})
    )
    monkeypatch.setenv(HOME_ENV, str(home))
    cli.main(["--unrated", "2026-12-16"])
    out = capsys.readouterr().out
    assert "never checked (2)" in out and "Newco" in out
