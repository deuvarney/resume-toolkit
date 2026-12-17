"""`eligibility` over saved postings (made-up), with a made-up profile."""

from rtk_core.paths import HOME_ENV
from rtk_eligibility import cli


def test_reports_verdicts(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    (home / "reference").mkdir(parents=True)
    (home / "reference" / "applicant-profile.toml").write_text('[location]\nhome_states = ["OR", "NM"]\n')
    monkeypatch.setenv(HOME_ENV, str(home))
    post = tmp_path / "1.md"
    post.write_text(
        "# Engineer — Acme\n\nhttps://x\nRemote · Remote, USA\nSaved\n\n---\n\n"
        "We are currently only able to hire in California, Texas, and New York.\n"
    )
    assert cli.main([str(post)]) == 0
    captured = capsys.readouterr()
    assert "[excluded] Engineer" in captured.out and "excluded: 1" in captured.err
    cli.main(["--only", "limited", str(post)])
    assert "[excluded]" not in capsys.readouterr().out
