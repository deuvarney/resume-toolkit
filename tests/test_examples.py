"""The samples in examples/ are a working starting point: the sample config
passes `toolkit check`, every sample file loads in the plugin that reads it,
and the sample resume passes the resume checker and renders to one page."""

import datetime as dt
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from rtk_core.cli import check_config, cmd_init
from rtk_core.paths import Paths
from rtk_core.plugins import create
from rtk_core.testing import sandbox
from rtk_documents import parse_resume
from rtk_eligibility.rules import load_profile
from rtk_signals import core as cs

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples" / "user"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def test_sample_config_passes_toolkit_check():
    assert check_config(Paths(home=EX, repo=ROOT)) == []


def test_sample_profile_loads():
    p = load_profile(EX / "reference" / "applicant-profile.toml")
    assert p["home_states"] == ["OR", "NM"] and p["relocate"] is False


def test_sample_ratings_and_layoffs_load(tmp_path):
    ctx = sandbox(tmp_path)
    cfg = {**create("scorer", "company_signals", ctx).settings, "_home": str(EX)}
    report = []
    sig = {"ratings": cs.load_ratings(cfg), "layoffs": cs.load_layoffs(cfg, report)}
    assert "SKIPPED" not in " ".join(report)
    day = dt.date(2026, 12, 16)
    assert cs.summarize("Umbrella Health", sig, cfg, day)["ratings"][0]["rating"] == 3.9
    assert cs.summarize("Stark Payments", sig, cfg, day)["layoffs"]["workers"] == 120
    assert cs.summarize("Wayne Logistics", sig, cfg, day)["ratings"] == []


def test_sample_applications_csv_header():
    import csv

    from rtk_scoring.tidy import COLUMNS, tidy

    path = EX / "reference" / "applications.csv"
    assert path.read_text().splitlines()[0] == ",".join(COLUMNS)
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        res = tidy(list(reader), reader.fieldnames)
    assert not res.fixes and not res.likely and not res.warnings  # the sample is already tidy


def test_sample_resume_passes_the_checker(tmp_path):
    ctx = sandbox(tmp_path)
    resume = parse_resume((EX / "base" / "Resume_Base.txt").read_text())
    fmt = create("format", "classic", ctx)
    for name in ctx.config.section("documents")["linters"]:
        assert create("linter", name, ctx).lint(resume, fmt) == [], name


@pytest.mark.slow
@pytest.mark.skipif(
    not Path(CHROME).exists() or not shutil.which("qlmanage"), reason="needs Google Chrome and qlmanage"
)
@pytest.mark.parametrize("name", ["Resume_Base.txt", "CoverLetter_Base.txt"])
def test_sample_documents_render_one_page(tmp_path, name):
    env = {**os.environ, "RESUME_TOOLKIT_HOME": str(EX)}  # the sample config, not yours
    r = subprocess.run(
        [sys.executable, "-m", "rtk_documents.cli", str(EX / "base" / name), "-o", str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        cwd=ROOT,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "(1 page)" in r.stdout


def test_every_sample_init_copies_is_tracked():
    """A file that only exists on one machine makes `toolkit init` crash on a fresh clone."""
    needed = ["examples/CLAUDE.local.md", *(str(p.relative_to(ROOT)) for p in EX.rglob("*") if p.is_file())]
    got = subprocess.run(["git", "ls-files", "--", "examples"], cwd=ROOT, capture_output=True, text=True, check=True)
    assert set(needed) <= set(got.stdout.splitlines())


@pytest.mark.skipif(not (ROOT / "CLAUDE.local.md").exists(), reason="init would create CLAUDE.local.md in the repo")
def test_init_copies_without_overwriting(tmp_path, capsys):
    home = tmp_path / "home"
    (home / "reference").mkdir(parents=True)
    (home / "reference" / "applications.csv").write_text("mine\n")
    cmd_init(Paths(home=home, repo=ROOT))
    assert (home / "toolkit.toml").exists() and (home / "base" / "Resume_Base.txt").exists()
    assert (home / "reference" / "applications.csv").read_text() == "mine\n"
    assert "kept" in capsys.readouterr().out


def test_source_template_loads_from_plugin_dirs_and_passes_its_tests(monkeypatch):
    """examples/source-template is a working plugin: it loads the way a private
    source does (plugin_dirs / RTK_PLUGIN_DIRS) and its own tests pass."""
    from rtk_core import plugins

    template = ROOT / "examples" / "source-template"
    monkeypatch.setenv(plugins.LOCAL_ENV, str(template))
    plugins.reset()
    try:
        cls = plugins.plugin_class("source", "example_board")
        assert cls.terms and cls.api == 1
    finally:
        monkeypatch.delenv(plugins.LOCAL_ENV)
        plugins.reset()
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(template / "tests")],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert out.returncode == 0, out.stdout + out.stderr
