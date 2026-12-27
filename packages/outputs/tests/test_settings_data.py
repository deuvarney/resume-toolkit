"""data/settings.js for the preferences page (#73): schemas, your settings as written,
profiles with their chains, the frontend template, skill suggestions."""

import json

from rtk_core.config import Config
from rtk_core.testing import sandbox
from rtk_outputs.settings_data import FRONTEND_TEMPLATE, settings_data, skills_index
from rtk_outputs.viewer import Viewer


def test_settings_data_has_schemas_values_profiles_and_the_template(tmp_path):
    ctx = sandbox(tmp_path)
    d = settings_data(ctx, {"React": 3, "Rust": 5})
    skills = d["plugins"]["skills"]
    assert skills["kinds"] == ["scorer"] and skills["schema"]["common_points_each"]["declared"]
    assert skills["base"] == ctx.config.data["plugins"]["skills"]  # as written in the file
    assert d["plugins"]["stack"]["schema"]["dealbreakers"]["type"] == "table[regex]"
    assert d["profiles"]["strict-stack"]["chain"] == ["strict-stack", "default"]
    assert d["profiles"]["strict-stack"]["own"]["plugins"] == {"skills": {"common_points_each": 0}}
    assert d["profiles"]["strict-stack"]["sources"] == ctx.config.profile("default")["sources"]
    assert d["default_profile"] == "default" and d["config"] == "toolkit.toml"
    assert d["templates"]["frontend"] == json.loads(json.dumps(FRONTEND_TEMPLATE))
    assert d["skills"] == [["Rust", 5], ["React", 3]]  # most seen first


def test_the_frontend_template_resolves_as_a_profile(tmp_path):
    ctx = sandbox(tmp_path)
    data = json.loads(json.dumps(ctx.config.data))
    data["profiles"]["fe"] = {"extends": "default", **FRONTEND_TEMPLATE["body"]}
    cfg = Config(data, ctx.config.path)
    p = cfg.profile("fe")
    run = cfg.for_profile(p)
    assert run.plugin_settings("backend_focus")["backend_only_penalty"] == 12
    assert run.plugin_settings("skills")["common_points_each"] == 2
    # the sample ships the same profile
    assert ctx.config.profile("frontend")["plugins"] == FRONTEND_TEMPLATE["body"]["plugins"]


def test_every_template_is_a_valid_profile_body(tmp_path):
    import re

    from rtk_outputs.settings_data import TEMPLATES

    assert list(TEMPLATES)[:2] == ["blank", "frontend"]
    assert {"fullstack", "backend", "platform", "data", "mobile"} <= set(TEMPLATES)
    ctx = sandbox(tmp_path)
    for key, t in TEMPLATES.items():
        assert t["label"] and t["help"], key
        assert "my_skills" not in (t["body"]["plugins"].get("skills") or {}), key  # never your skills
        for rx, pts in (t["body"]["plugins"].get("title_bonus") or {}).get("patterns", []):
            re.compile(rx)
            assert isinstance(pts, int)
        data = json.loads(json.dumps(ctx.config.data))
        data["profiles"]["t"] = {"extends": "default", **t["body"]}
        cfg = Config(data, ctx.config.path)
        cfg.for_profile(cfg.profile("t"))  # resolves
    assert TEMPLATES["blank"]["body"]["plugins"] == {}
    assert TEMPLATES["backend"]["body"]["plugins"]["backend_focus"] == {
        "backend_only_penalty": 0,
        "mainly_backend_penalty": 0,
    }
    assert "#17" in TEMPLATES["backend"]["help"]


def test_skills_index_keeps_days_that_exist_and_ignores_dry_runs(tmp_path):
    path = tmp_path / "skills.json"
    cards = [
        {"status": "match", "skills": ["React", "Go"], "lacking_skills": ["Go"]},
        {"status": "rejected", "skills": ["PHP"]},
    ]
    assert skills_index(path, "2026-01-05", cards, ["2026-01-05"]) == {"React": 1, "Go": 1}
    total = skills_index(path, "2026-01-06", [{"status": "less", "skills": ["React"]}], ["2026-01-05", "2026-01-06"])
    assert total == {"React": 2, "Go": 1}
    assert skills_index(path, "dry-run", [{"status": "match", "skills": ["Elm"]}], ["2026-01-06"]) == {"React": 1}


def test_publish_writes_the_preferences_page_and_its_data(tmp_path):
    ctx = sandbox(tmp_path)
    v = Viewer(ctx, {})
    card = {"status": "match", "skills": ["React"], "posted_at": ""}
    v.publish("2026-01-05", "2026-01-05", {"runs": []}, [card], None)
    jobs = ctx.paths.jobs
    for name in ("index.html", "preferences.html", "shared.js", "data/settings.js", "data/skills.json"):
        assert (jobs / name).exists(), name
    js = (jobs / "data" / "settings.js").read_text()
    data = json.loads(js.split("JOBWATCH.settings = ", 1)[1].rstrip(";\n"))
    assert data["skills"] == [["React", 1]] and "skills" in data["plugins"]
    assert 'src="shared.js"' in (jobs / "index.html").read_text()
    assert 'href="preferences.html"' in (jobs / "index.html").read_text()
