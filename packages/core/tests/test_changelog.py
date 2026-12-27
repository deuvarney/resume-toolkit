"""Changelog fragments: collected into CHANGELOG.md, and the branch check."""

import subprocess

import pytest

from rtk_core import changelog

LOG = "# Changelog\n\nIntro.\n\n## Unreleased\n\n- **Old entry**: already there.\n\n## 0.0.1\n\n- First.\n"


def repo(tmp_path, log=LOG):
    (tmp_path / "CHANGELOG.md").write_text(log)
    (tmp_path / "changes").mkdir()
    (tmp_path / "changes" / "README.md").write_text("how to\n")
    return tmp_path


def test_collect_adds_fragments_in_name_order_and_deletes_them(tmp_path):
    r = repo(tmp_path)
    (r / "changes" / "47-dates.md").write_text("- **Dates** (#47): posted and found.\n")
    (r / "changes" / "12-views.md").write_text("- **Views** (#12): saved.\n  Second line.\n")
    assert changelog.pending(r) == "- **Views** (#12): saved.\n  Second line.\n- **Dates** (#47): posted and found.\n"
    assert changelog.collect(r) == 2
    text = (r / "CHANGELOG.md").read_text()
    assert text.startswith(
        "# Changelog\n\nIntro.\n\n## Unreleased\n\n- **Views** (#12): saved.\n  Second line.\n"
        "- **Dates** (#47): posted and found.\n- **Old entry**"
    )
    assert "## 0.0.1\n\n- First." in text
    assert [p.name for p in (r / "changes").iterdir()] == ["README.md"]
    assert changelog.collect(r) == 0  # nothing left: CHANGELOG.md unchanged
    assert (r / "CHANGELOG.md").read_text() == text


def test_collect_into_an_empty_unreleased_section(tmp_path):
    r = repo(tmp_path, "# Changelog\n\n## Unreleased\n\n## 0.0.1\n\n- First.\n")
    (r / "changes" / "a.md").write_text("- **A**: new.\n")
    changelog.collect(r)
    assert (r / "CHANGELOG.md").read_text() == "# Changelog\n\n## Unreleased\n\n- **A**: new.\n\n## 0.0.1\n\n- First.\n"


def test_collect_needs_an_unreleased_heading(tmp_path):
    r = repo(tmp_path, "# Changelog\n\n## 0.0.1\n")
    (r / "changes" / "a.md").write_text("- **A**\n")
    with pytest.raises(ValueError):
        changelog.collect(r)


def git(r, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=r,
        check=True,
        capture_output=True,
        env=changelog.git_env(),  # never the repo a pre-commit hook is committing to
    )


def test_check_wants_a_fragment_for_package_changes(tmp_path, monkeypatch):
    # as inside a pre-commit hook: GIT_DIR points at another repository (a decoy)
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    git(decoy, "init", "-q")
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(decoy / ".git" / "index"))
    tmp_path = tmp_path / "repo"
    tmp_path.mkdir()
    r = repo(tmp_path)
    git(r, "init", "-q", "-b", "main")
    (r / "packages").mkdir()
    (r / "packages" / "x.py").write_text("a = 1\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "base")
    git(r, "switch", "-q", "-c", "feature")
    (r / "README.md").write_text("docs only\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "docs")
    assert changelog.check(r, "main") is None  # no package change: no fragment needed
    (r / "packages" / "x.py").write_text("a = 2\n")
    git(r, "commit", "-q", "-am", "change code")
    assert "adds no changelog fragment" in changelog.check(r, "main")
    (r / "changes" / "x.md").write_text("- **X**: changed.\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "fragment")
    assert changelog.check(r, "main") is None
    git(r, "switch", "-q", "-c", "chore", "main")
    (r / "packages" / "x.py").write_text("a = 3\n")
    git(r, "commit", "-q", "-am", "tidy [skip changelog]")
    assert changelog.check(r, "main") is None
    assert not list((decoy / ".git" / "refs" / "heads").iterdir())  # no commits reached the decoy
