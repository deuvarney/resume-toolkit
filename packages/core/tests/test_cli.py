"""`toolkit` commands and the config migration, in a temp home folder."""

import tomllib

import pytest

from rtk_core import CONFIG_VERSION
from rtk_core import cli as tk
from rtk_core.config import Config
from rtk_core.migrate import dump, from_v0
from rtk_core.paths import Paths
from rtk_core.testing import REPO, SAMPLE_CONFIG

V0 = {  # the pre-plugin rules layout (made-up values)
    "source": {"list_url": "https://builtin.com/jobs/remote?page={page}&daysSinceUpdated={days}", "default_days": 3},
    "pacing": {"delay_seconds": [7, 12], "backoff_seconds": [120], "max_requests": 50, "max_pages": 10},
    "titles": {"area_words": ["software"], "role_words": ["engineer"], "exclude_words": ["intern"]},
    "location": {"us_patterns": ["USA"]},
    "stack": {
        "my_languages": "Python",
        "optional_markers": "plus",
        "required_markers": "must",
        "dealbreakers": {"Go": r"\bGo\b"},
        "reject_on_title": ["Go"],
    },
    "headings": {"required": "requir", "other": "nice"},
    "dedupe": {"forget_after_days": 60},
    "recommend": {
        "salary_points": 30,
        "my_skills": ["React"],
        "industry_bonus_pattern": "fintech",
        "applied_before_penalty": 7,
        "title_bonus": [["x", 1]],
    },
    "applied": {"table": "reference/applications.csv"},
}


def test_migrate_v0_maps_every_section():
    new = from_v0(V0)
    assert new["config_version"] == CONFIG_VERSION and new["jobwatch"]["forget_after_days"] == 60
    p = new["plugins"]
    assert p["builtin"]["default_days"] == 3 and p["builtin"]["max_pages"] == 10
    assert p["stack"]["headings"] == {"required": "requir", "other": "nice"}
    assert p["industry"] == {"pattern": "fintech"} and p["applied"]["applied_before_penalty"] == 7
    assert p["title_bonus"] == {"patterns": [["x", 1]]}
    assert new["profiles"]["default"]["sources"] == ["builtin"]


def test_dump_round_trips_regexes_and_tables():
    data = from_v0(V0)
    assert tomllib.loads(dump(data)) == data


def test_cmd_migrate_writes_once(tmp_path, capsys):
    old = tmp_path / "old.toml"
    old.write_text(dump(V0, "# ----- CHANGELOG\n# 2026-01-01  Started.\n# " + "-" * 30 + "\n"))
    paths = Paths(home=tmp_path / "home", repo=REPO)
    assert tk.cmd_migrate(paths, old) == 0
    assert Config.load(paths.config).profile()["sources"] == ["builtin"]
    assert tk.cmd_migrate(paths, old) == 1 and "not overwriting" in capsys.readouterr().out


def test_check_plugins_version(tmp_path, capsys):
    paths = Paths(home=tmp_path, repo=REPO)
    (tmp_path / "toolkit.toml").write_text(SAMPLE_CONFIG.read_text())
    assert tk.cmd_check(paths) == 0
    assert "profile default (default)" in capsys.readouterr().out
    tk.cmd_plugins(paths)
    out = capsys.readouterr().out
    assert "sources:" in out and "builtin" in out and "api 1" in out
    tk.cmd_version(paths)
    assert "plugin API 1" in capsys.readouterr().out


def test_check_reports_problems(tmp_path, capsys):
    paths = Paths(home=tmp_path, repo=REPO)
    (tmp_path / "toolkit.toml").write_text(
        'config_version = 1\n[profiles.default]\nsources = ["nope"]\n[documents]\nlinters = ["nope2"]\n'
    )
    assert tk.cmd_check(paths) == 1
    out = capsys.readouterr().out
    assert "no source plugin named 'nope'" in out and "no linter plugin named 'nope2'" in out
    assert tk.check_config(Paths(home=tmp_path / "missing", repo=REPO))[0].startswith("no config at")


def test_main_dispatch(capsys):
    assert tk.main(["version"]) == 0
    with pytest.raises(SystemExit):
        tk.main(["bogus"])
