"""rtk-core: config profiles and versions, the plugin registry, shared helpers."""

import pytest

from rtk_core import CONFIG_VERSION, PLUGIN_API
from rtk_core.api import Check, Scorer
from rtk_core.config import Config, ConfigError
from rtk_core.plugins import PluginError, create, plugin_class, register, unregister
from rtk_core.testing import sample_config, sandbox
from rtk_core.util import (
    age_minutes,
    job_dates,
    local_iso,
    norm_url,
    posted_at_from,
    posted_text,
    salary_range,
    salary_top,
    skill_list,
    skill_name,
)


# --------------------------------------------------------------------- config
def cfg(**profiles):
    return Config({"config_version": CONFIG_VERSION, "profiles": profiles}, "test.toml")


def test_profile_extends_and_overrides():
    c = cfg(
        default={"sources": ["a"], "checks": ["x"], "description": "base"},
        other={"extends": "default", "sources": ["b"]},
    )
    p = c.profile("other")
    assert (p["sources"], p["checks"], p["description"], p["name"]) == (["b"], ["x"], "base", "other")


def test_profile_errors():
    with pytest.raises(ConfigError, match="no profile 'nope'"):
        cfg(default={}).profile("nope")
    with pytest.raises(ConfigError, match="extends itself"):
        cfg(a={"extends": "b"}, b={"extends": "a"}).profile("a")


@pytest.mark.parametrize("version, msg", [(None, "missing config_version"), (CONFIG_VERSION + 1, "VERSIONING.md")])
def test_config_version_is_checked(version, msg):
    data = {} if version is None else {"config_version": version}
    with pytest.raises(ConfigError, match=msg):
        Config(data, "x.toml")


def test_missing_config_points_at_init(tmp_path):
    with pytest.raises(ConfigError, match="toolkit init"):
        Config.load(tmp_path / "toolkit.toml", "examples/user/toolkit.toml")


def test_sample_config_loads_every_profile():
    c = sample_config()
    for name in c.profiles:
        assert c.profile(name)["sources"]


# ------------------------------------------------------------------- registry
def test_installed_plugin_loads_with_settings(tmp_path):
    ctx = sandbox(tmp_path)
    title = create("check", "title", ctx)
    assert title.ok("Senior Software Engineer")


def test_unknown_plugin_lists_installed():
    with pytest.raises(PluginError, match="installed: .*title"):
        plugin_class("check", "no_such_check")


def test_registered_plugin_and_api_check():
    class Good(Scorer):
        name = "test_good"

    class Old(Check):
        name = "test_old"
        api = PLUGIN_API + 99

    register(Good)
    register(Old)
    try:
        assert plugin_class("scorer", "test_good") is Good
        with pytest.raises(PluginError, match="targets plugin API"):
            plugin_class("check", "test_old")
    finally:
        unregister(Good)
        unregister(Old)


def test_settings_override_defaults():
    class WithDefaults(Scorer):
        name = "test_defaults"
        defaults = {"a": 1, "b": [1]}

    s = WithDefaults(None, {"a": 2})
    assert s.settings == {"a": 2, "b": [1]}
    s.settings["b"].append(2)
    assert WithDefaults.defaults["b"] == [1]  # defaults are copied, never shared


# --------------------------------------------------------------------- helpers
@pytest.mark.parametrize(
    "salary, expected",
    [
        ("110K-160K Annually", (110000, 160000)),
        ("$180,000 - $220,000", (180000, 220000)),
        ("$50-$70 Hourly", (104000, 145600)),
        ("150K Annually", (150000, 150000)),
        ("2M-5M Annually", (0, 0)),  # millions read right, but not a believable US salary: not listed
        ("$1.2M-$1.4M Annually", (1200000, 1400000)),
        ("$1.2M", (1200000, 1200000)),
        ("$5,000 Monthly", (5000, 5000)),  # "M" of a word is not millions
        ("$5,000 MONTHLY", (5000, 5000)),
        ("", (0, 0)),
        (None, (0, 0)),
    ],
)
def test_salary_range(salary, expected):
    assert salary_range(salary) == expected


def test_salary_top():
    assert salary_top("110K-160K Annually") == 160000 and salary_top("") == 0


@pytest.mark.parametrize(
    "raw, name",
    [
        ("Next.Js", "Next.js"),
        ("Ci/Cd Pipelines", "CI/CD Pipelines"),
        ("Asp.Net Core", "ASP.NET Core"),
        ("Graphql", "GraphQL"),
        ("Server-Sent Events (Sse)", "Server-Sent Events (SSE)"),
        ("Neo4J", "Neo4j"),
        ("Uv", "uv"),
        ("Arcgis Javascript Api 4.X", "Arcgis JavaScript API 4.x"),
        ("Git", "Git"),
        ("Go", "Go"),
        ("GCP", "GCP"),
        ("Kubernetes", "Kubernetes"),
        ("End-To-End Testing", "End-To-End Testing"),
        ("Win32", "Win32"),
    ],
)
def test_skill_name(raw, name):
    assert skill_name(raw) == name


def test_skill_list_drops_repeats():
    assert skill_list(["Git", "git", "Ci/Cd", "CI/CD", " Docker "]) == ["Git", "CI/CD", "Docker"]


@pytest.mark.parametrize(
    "posted, minutes",
    [
        ("30 Minutes Ago", 30),
        ("An Hour Ago", 60),
        ("2 Hours Ago", 120),
        ("Yesterday", 1440),
        ("3 Days Ago", 4320),
        ("A Minute Ago", 1),
        ("a day ago", 1440),
        ("2 Weeks Ago", 20160),
        ("1 month ago", 43200),
        ("Reposted", 99999),
        ("", 99999),
    ],
)
def test_age_minutes(posted, minutes):
    assert age_minutes(posted) == minutes


def test_posted_text_round_trips_through_age():
    import datetime as dt

    now = dt.datetime(2026, 12, 16, 12, tzinfo=dt.UTC)
    for delta, minutes in ((dt.timedelta(minutes=5), 5), (dt.timedelta(hours=3), 180), (dt.timedelta(days=2), 2880)):
        assert age_minutes(posted_text(now - delta, now)) == minutes


# ---------------------------------------------------------------- local plugin folders
def test_local_plugin_folder(tmp_path, monkeypatch):
    from rtk_core import plugins

    folder = tmp_path / "my-plugin"
    (folder / "src" / "my_local_plugin").mkdir(parents=True)
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "my-local-plugin"\nversion = "9.9.9"\n'
        '[project.entry-points."rtk.plugins"]\n"scorer.local_demo" = "my_local_plugin:Demo"\n'
    )
    (folder / "src" / "my_local_plugin" / "__init__.py").write_text(
        "from rtk_core.api import Scorer\n\nclass Demo(Scorer):\n    name = 'local_demo'\n    description = 'demo'\n"
    )
    monkeypatch.setenv(plugins.LOCAL_ENV, str(folder))
    plugins.reset()
    try:
        assert plugin_class("scorer", "local_demo").description == "demo"
        row = next(r for r in plugins.describe() if r[1] == "local_demo")
        assert row[3] == "9.9.9" and "local:" in row[2]
    finally:
        monkeypatch.delenv(plugins.LOCAL_ENV)
        plugins.reset()


def test_local_plugin_folder_without_pyproject(tmp_path, monkeypatch):
    from rtk_core import plugins

    monkeypatch.setenv(plugins.LOCAL_ENV, str(tmp_path))
    plugins.reset()
    try:
        with pytest.raises(PluginError, match="no pyproject.toml"):
            plugins.available()
    finally:
        monkeypatch.delenv(plugins.LOCAL_ENV)
        plugins.reset()


def test_local_iso():
    import datetime as dt

    assert local_iso(dt.date(2026, 1, 5)) == "2026-01-05T00:00:00"
    assert local_iso(dt.datetime(2026, 1, 5, 9, 30, 15, 999)) == "2026-01-05T09:30:15"
    aware = dt.datetime(2026, 1, 5, 12, 0, tzinfo=dt.UTC)
    assert local_iso(aware) == aware.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")


def test_posted_at_from_listing_text():
    assert posted_at_from("3 Hours Ago", "2026-01-05T09:00:00") == "2026-01-05T06:00:00"
    assert posted_at_from("Yesterday", "2026-01-05T09:00:00") == "2026-01-04T09:00:00"
    assert posted_at_from("", "2026-01-05T09:00:00") == ""  # no age in the text
    assert posted_at_from("2 Days Ago", "") == ""  # found time unknown
    assert posted_at_from("2 Days Ago", "garbage") == ""


def test_job_dates_backfill():
    runs = [{"n": 1, "at": "08:00"}, {"n": 2, "at": "14:15", "started_at": "2026-01-05T14:15:02"}]
    assert job_dates({"run": 1, "posted": "1 Hours Ago"}, "2026-01-05", runs) == (
        "2026-01-05T07:00:00",
        "2026-01-05T08:00:00",
    )
    assert job_dates({"run": 2}, "2026-01-05", runs) == ("", "2026-01-05T14:15:02")
    assert job_dates({"run": 9}, "2026-01-05", runs) == ("", "2026-01-05T00:00:00")  # run record missing
    saved = {"posted_at": "2026-01-01T00:00:00", "found_at": "2026-01-02T03:04:05", "posted": "2 Hours Ago"}
    assert job_dates(saved, "2026-01-05", runs) == ("2026-01-01T00:00:00", "2026-01-02T03:04:05")  # kept as saved
    assert job_dates({"run": 1}, "dry-run", runs) == ("", "")


def test_package_tests_never_see_the_real_home_or_local_plugins():
    """#6: the root conftest gives every package test an empty home of its own."""
    import os

    from rtk_core import plugins
    from rtk_core.paths import Paths

    p = Paths()
    assert p.home != p.repo / "user"
    assert not p.config.exists()
    assert "RTK_PLUGIN_DIRS" not in os.environ
    assert plugins.local_dirs() == []


def test_local_dirs_reads_the_config_of_the_paths_given(tmp_path):
    from rtk_core import plugins
    from rtk_core.paths import Paths

    home = tmp_path / "elsewhere"
    home.mkdir()
    (home / "toolkit.toml").write_text('[toolkit]\nplugin_dirs = ["plug"]\n')
    got = plugins.local_dirs(Paths(home=home))
    assert [d.name for d in got] == ["plug"]
    assert plugins.local_dirs() == []  # the default (isolated) home has no config


@pytest.mark.parametrize(
    "a, b, same",
    [
        ("https://jobs.example.com/acme/1", "http://www.Jobs.Example.com/acme/1/", True),
        ("https://example.com/j/1?utm_source=x&gh_src=y&ref=z", "https://example.com/j/1", True),
        ("https://example.com/j/1#apply", "example.com/j/1", True),
        ("https://example.com/j?gh_jid=5&b=2", "https://example.com/j?b=2&gh_jid=5&utm_medium=m", True),
        ("https://example.com/j/1", "https://example.com/j/2", False),
        ("https://example.com/j?gh_jid=5", "https://example.com/j?gh_jid=6", False),
    ],
)
def test_norm_url(a, b, same):
    """#20: tracking parameters, scheme, "www.", case of the host and a trailing slash don't count."""
    assert (norm_url(a) == norm_url(b)) is same and norm_url(a)
    assert norm_url("") == "" and norm_url(None) == ""


# ------------------------------------------------------ unknown settings (#83)
def test_toolkit_check_warns_about_settings_no_plugin_reads():
    import copy

    from rtk_core.cli import setting_warnings

    assert setting_warnings(sample_config()) == []  # the sample uses only real settings
    data = copy.deepcopy(sample_config().data)
    data["plugins"].setdefault("applied", {})["applied_befor_months"] = 12
    data["plugins"].setdefault("boards", {})["filters"] = {"days": 3}  # every source may have filters
    data["plugins"]["nosuchplugin"] = {"x": 1}
    got = setting_warnings(Config(data, sample_config().path))
    assert got == [
        "[plugins.applied] applied_befor_months: not a setting of 'applied', so it does nothing; "
        "did you mean 'applied_before_months'?",
        "[plugins.nosuchplugin]: no installed plugin is named 'nosuchplugin', so these settings are unused",
    ]


# --------------------------------------------- a profile's own plugin settings
def test_profile_plugin_settings_merge_down_the_chain_and_override_the_base():
    import copy

    data = copy.deepcopy(sample_config().data)
    data.setdefault("plugins", {})["skills"] = {"skill_points_each": 6, "common_points_each": 2}
    data["profiles"]["strict"] = {"extends": "default", "plugins": {"skills": {"common_points_each": 0}}}
    data["profiles"]["stricter"] = {"extends": "strict", "plugins": {"skills": {"skill_points_max": 24}}}
    cfg = Config(data, sample_config().path)
    p = cfg.profile("stricter")
    assert p["plugins"] == {"skills": {"common_points_each": 0, "skill_points_max": 24}}
    assert p["scorers"] == cfg.profile("default")["scorers"]  # the rest still comes from extends
    run = cfg.for_profile(p).plugin_settings("skills")
    assert run == {"skill_points_each": 6, "common_points_each": 0, "skill_points_max": 24}
    assert cfg.plugin_settings("skills")["common_points_each"] == 2  # the base config is untouched
    assert cfg.for_profile(cfg.profile("default")) is cfg  # no overrides: the same config


def test_profile_plugin_settings_must_be_tables():
    import copy

    data = copy.deepcopy(sample_config().data)
    data["profiles"]["bad"] = {"extends": "default", "plugins": {"skills": 3}}
    with pytest.raises(ConfigError):
        Config(data, sample_config().path).profile("bad")


def test_toolkit_check_warns_about_unknown_settings_in_a_profile():
    import copy

    from rtk_core.cli import setting_warnings

    data = copy.deepcopy(sample_config().data)
    data["profiles"]["strict"] = {"extends": "default", "plugins": {"skills": {"common_point_each": 0}}}
    got = setting_warnings(Config(data, sample_config().path))
    assert got == [
        "[profiles.strict.plugins.skills] common_point_each: not a setting of 'skills', so it does nothing; "
        "did you mean 'common_points_each'?"
    ]
