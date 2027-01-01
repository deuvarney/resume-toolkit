"""The Pages demo build (scripts/build_demo.py): the demo config is valid, postings are cut
to excerpts, nothing but the pages and trimmed data is published, and no private string
gets in. Everything here is made up (Acme etc.); the network is never used."""

import importlib.util
import json
from pathlib import Path

import pytest

from rtk_core.cli import check_config
from rtk_core.paths import Paths

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_demo", ROOT / "scripts" / "build_demo.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

LONG = "Acme builds tools for teams. " * 40


def day_file(jobs):
    data = {"day": "2026-01-02", "jobs": jobs, "runs": [], "errors": ["x"], "error_jobs": [{"id": 1}], "live": {"a": 1}}
    return f'window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH["2026-01-02"] = {json.dumps(data)};\n'


def job(**kw):
    return {
        "id": "g1", "title": "Staff Engineer", "company": "Acme", "score": 70, "description": LONG,
        "posting": "postings/g1.md", "forms": {"dir": "x"}, "warnings": [{"stacks": ["Go"], "line": LONG}],
        **kw,
    }  # fmt: skip


def test_demo_config_passes_toolkit_check():
    assert check_config(Paths(home=ROOT / "demo", repo=ROOT)) == []


def test_every_demo_profile_exists():
    from rtk_core.config import Config

    cfg = Config.load(ROOT / "demo" / "toolkit.toml", ROOT / "examples" / "user" / "toolkit.toml")
    for name in demo.PROFILES:
        assert cfg.profile(name)["sources"] == ["boards"]


def test_excerpt_cuts_on_a_word_and_marks_it():
    out = demo.excerpt(LONG)
    assert len(out) <= demo.EXCERPT + 1 and out.endswith("…") and not out.endswith(" …")
    assert demo.excerpt("short  text\n here") == "short text here"
    assert demo.excerpt(None) == ""


def test_trim_day_shortens_text_and_drops_paths_and_errors():
    got = demo.trim_day(day_file([job(blocker_line=LONG)]))
    data = json.loads(got.split(" = ", 2)[2].rstrip(";\n"))
    card = data["jobs"][0]
    assert len(card["description"]) <= demo.EXCERPT + 1
    assert len(card["warnings"][0]["line"]) <= demo.LINE + 1 and len(card["blocker_line"]) <= demo.LINE + 1
    assert card["posting"] is None and card["forms"] is None
    assert data["errors"] == [] and data["error_jobs"] == [] and data["live"] is None


def test_trim_day_rejects_an_unknown_layout():
    with pytest.raises(ValueError):
        demo.trim_day("window.x = 1;")


def test_inject_adds_the_banner_once():
    html = "<html><head><title>t</title></head><body><p>x</p><!-- see demo/demo.js --></body></html>"  # a mention is not the tag
    once = demo.inject(html)
    assert once.count('src="demo.js"') == 1 and once.endswith("</body></html>")
    assert once.index("demo-boot.js") < once.index("<title>")  # first thing in <head>, before any page script
    assert demo.inject(once) == once


def make_home(tmp_path, name, jobs):
    home = tmp_path / name
    (home / "jobs" / "data").mkdir(parents=True)
    (home / "jobs" / "postings").mkdir()
    (home / "jobs" / "postings" / "g1.md").write_text(LONG)
    (home / "jobs" / "logs").mkdir()
    (home / "jobs" / "seen.json").write_text("{}")
    for page in demo.PAGES:
        (home / "jobs" / page).write_text("<html><head></head><body></body></html>" if page.endswith(".html") else "//")
    (home / "jobs" / "data" / "2026-01-02.js").write_text(day_file(jobs))
    (home / "jobs" / "data" / "index.js").write_text("JOBWATCH.days = [];\n")
    (home / "jobs" / "data" / "settings.js").write_text("JOBWATCH.settings = {};\n")
    (home / "jobs" / "data" / "applications.js").write_text("JOBWATCH.applications = {};\n")
    return home


def runs_of(out):
    text = (out / "data" / "runs.js").read_text()
    return json.loads(text.removeprefix("window.DEMO_RUNS = ").rstrip(";\n"))


def dated(n, prefix="j"):
    """n made-up cards, posted one hour apart (later ids are newer)."""
    return [job(id=f"{prefix}{i}", posted_at=f"2026-01-02T{i:02d}:00:00") for i in range(n)]


def parse(text):
    return json.loads(text.split(" = ", 2)[2].rstrip(";\n"))


def test_spread_puts_the_newest_postings_on_the_latest_day_and_keeps_every_card():
    data = parse(day_file(dated(10)))
    data["runs"] = [{"pages": 2, "listed": 50, "new": 10, "status": "done"}]
    days = demo.spread(data, "2026-01-02")
    assert list(days) == ["2026-01-02", "2026-01-01", "2025-12-31", "2025-12-30"]  # four sample days
    assert [len(d["jobs"]) for d in days.values()] == [4, 3, 2, 1]
    latest = days["2026-01-02"]["jobs"]
    assert [j["id"] for j in latest] == ["j9", "j8", "j7", "j6"]  # newest first
    assert all(j["is_new"] for j in latest) and not any(j["is_new"] for j in days["2026-01-01"]["jobs"])
    assert all(j["found_at"].startswith(day) for day, d in days.items() for j in d["jobs"])
    assert sorted(j["id"] for d in days.values() for j in d["jobs"]) == sorted(f"j{i}" for i in range(10))
    assert days["2026-01-01"]["runs"][0]["new"] == 3 and days["2026-01-01"]["day"] == "2026-01-01"


def test_spread_skips_empty_days_for_a_tiny_run():
    days = demo.spread(parse(day_file(dated(1))), "2026-01-02")
    assert sum(len(d["jobs"]) for d in days.values()) == 1


def test_persona_comes_from_the_sample_resume():
    p = demo.persona()
    assert p["name"] == "Jane Doe" and [len(r["bullets"]) for r in p["roles"]] == [5, 4, 2]
    assert p["skills"][0]["category"] == "Frontend" and "React" in p["skills"][0]["items"]
    assert len(p["stories"]) >= 3 and all(s.endswith(".") for s in p["stories"])
    assert p["education"] and "@" in p["contact"]


def test_publish_writes_the_pages_the_days_and_each_run(tmp_path):
    out = tmp_path / "site"
    homes = {
        "backend": make_home(tmp_path, "backend", dated(6, "b")),
        "product": make_home(tmp_path, "product", dated(4, "p")),
    }
    assert demo.publish(homes, out) == 10
    files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    days = {f"data/{d}.js" for d in ("2025-12-30", "2025-12-31", "2026-01-01", "2026-01-02")}
    assert files == days | {
        "index.html", "preferences.html", "shared.js", "shared.css", "demo-boot.js", "demo.js", "demo-prepare.js",
        "demo-files.js",
        "demo-answers.js",
        "demo-answers-page.js",
        "demo-next.js",
        "demo-settings-page.js",
        "demo-welcome.js",
        "demo-editor.js",
        "demo-preview.js",
        "preview-click.js",
        "editor.html",
        "controls.js",
        "toml.js",
        "profile-edit.js",
        "whats-new.js",
        "whats-new-shots.js",
        "releases.html",
        "engineering.html",
        "settings.html",
        "answers.html",
        "terms.js",
        "demo.css", ".nojekyll", "data/runs.js", "data/persona.js",
        "data/vfs.js", "data/rules.js", "data/postings.js", "data/index.js", "data/dates.json", "data/settings.js", "data/applications.js",
    }  # fmt: skip
    page = (out / "index.html").read_text()
    assert page.index("demo-boot.js") < page.index("demo-files.js") < page.index("shared.js")  # before any page script
    assert "demo-prepare.js" in page
    assert "DEMO_PERSONA" in (out / "data" / "persona.js").read_text()
    assert '["2025-12-30", "2025-12-31", "2026-01-01", "2026-01-02"]' in (out / "data" / "index.js").read_text()
    shown = "".join((out / "data" / f"{d}.js").read_text() for d in ("2026-01-02", "2026-01-01"))
    assert LONG not in shown
    runs = runs_of(out)
    assert runs["order"] == ["all", "backend", "product"]
    count = lambda key: sum(len(d["jobs"]) for d in runs["runs"][key]["days"].values())  # noqa: E731
    assert (count("backend"), count("product"), count("all")) == (6, 4, 10)  # "all" is the union
    assert runs["runs"]["product"]["label"] == "Product & frontend" and runs["runs"]["product"]["blurb"]
    assert all(d["live"] is None for r in runs["runs"].values() for d in r["days"].values())
    latest = runs["runs"]["all"]["days"]["2026-01-02"]
    assert {j["id"][0] for j in latest["jobs"]} == {"b", "p"} and len(latest["runs"]) == 2  # both runs' records


def test_publish_skips_a_profile_that_produced_nothing(tmp_path):
    out = tmp_path / "site"
    empty = tmp_path / "product"
    (empty / "jobs" / "data").mkdir(parents=True)
    homes = {"backend": make_home(tmp_path, "backend", dated(2)), "product": empty}
    assert demo.publish(homes, out) == 2
    assert runs_of(out)["order"] == ["all", "backend"]


def test_publish_with_no_days_leaves_the_old_site(tmp_path):
    out = tmp_path / "site"
    out.mkdir()
    (out / "old.txt").write_text("keep")
    empty = tmp_path / "backend"
    (empty / "jobs" / "data").mkdir(parents=True)
    assert demo.publish({"backend": empty}, out) == 0
    assert (out / "old.txt").exists()


def test_demo_profiles_are_a_default_base_and_the_three_run_types_extending_it():
    from rtk_core.config import Config

    cfg = Config.load(ROOT / "demo" / "toolkit.toml", ROOT / "examples" / "user" / "toolkit.toml")
    assert list(cfg.profiles) == ["default", *demo.PROFILES] and cfg.default_profile() == "default"
    raw = cfg.profiles
    assert all(raw[name]["extends"] == "default" for name in demo.PROFILES)  # built on the base, not copies of it
    base = cfg.profile("default")
    for name in demo.PROFILES:  # same checks and scorers as the base; only the boards (and some scoring) differ
        assert cfg.profile(name)["scorers"] == base["scorers"] and cfg.profile(name)["checks"] == base["checks"]


def test_every_run_type_has_a_label_and_a_profile():
    from rtk_core.config import Config

    cfg = Config.load(ROOT / "demo" / "toolkit.toml", ROOT / "examples" / "user" / "toolkit.toml")
    assert set(demo.RUNS) == set(demo.PROFILES)
    for name, (label, blurb) in demo.RUNS.items():
        assert label and blurb and cfg.profile(name)


def test_demo_inputs_name_no_private_strings():
    """The demo's tracked inputs (config, banner, script) must not name the user."""
    from tests.test_privacy import identifying_strings

    try:
        found = identifying_strings()
    except FileNotFoundError:
        pytest.skip("no private files here")
    text = "\n".join(
        p.read_text().lower() for p in [*(ROOT / "demo").iterdir(), ROOT / "scripts" / "build_demo.py"] if p.is_file()
    )
    import re

    hits = [s for s in found if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", text)]
    assert not hits


def test_sample_salaries_are_stable_parseable_and_follow_level():
    from rtk_core.util import salary_range

    jobs = [{"id": f"x{i}", "title": "Engineer", "level": lvl} for i in range(400) for lvl in ("", "Senior", "Staff")]
    got = {(j["id"], j["level"]): demo.sample_salary(j) for j in jobs}
    assert got == {
        (j["id"], j["level"]): demo.sample_salary(j) for j in jobs
    }  # the same job always gets the same range
    listed = {k: v for k, v in got.items() if v}
    assert 0.65 < len(listed) / len(got) < 0.83  # about three in four; the rest stay unlisted
    assert all(v.endswith("(sample)") for v in listed.values())
    tops = {}
    for (_, level), text in listed.items():
        low, high = salary_range(text)
        assert 0 < low < high < 400_000, text
        tops.setdefault(level, []).append(high)
    avg = {level: sum(v) / len(v) for level, v in tops.items()}
    assert avg[""] < avg["Senior"] < avg["Staff"]


def test_add_sample_salaries_patches_only_unlisted_jobs_once(tmp_path):
    home = tmp_path / "h"
    (home / "jobs").mkdir(parents=True)
    state = {
        "matches": {f"m{i}": {"id": f"m{i}", "title": "Engineer", "level": "Senior", "salary": ""} for i in range(40)},
        "rejected": {"r": {"id": "r", "title": "Engineer", "salary": "$100K-$120K"}},
        "non_us": {},
        "runs": [],
    }
    (home / "jobs" / "2026-01-02.json").write_text(json.dumps(state))
    added = demo.add_sample_salaries(home)
    after = json.loads((home / "jobs" / "2026-01-02.json").read_text())
    assert 20 < added <= 40 and sum(bool(j["salary"]) for j in after["matches"].values()) == added
    assert (
        after["rejected"]["r"]["salary"] == "$100K-$120K" and after["runs"] == []
    )  # listed pay and the rest untouched
    assert demo.add_sample_salaries(home) == 0  # again: nothing new (stable, and no overwriting)


def test_boot_script_gets_the_build_day(tmp_path):
    assert 'var ANCHOR = "2026-03-04";' in demo.boot_script("2026-03-04")
    assert 'var ANCHOR = "";' in (ROOT / "demo" / "demo-boot.js").read_text()  # the source has none: no shifting


def test_the_pretend_home_folder_holds_the_sample_users_files():
    files = demo.vfs_files()
    assert sorted(files) == [
        "base/CoverLetter_Base.txt", "base/Resume_Base.txt", "reference/answers/README.md", "reference/answers/facts.md",
        "reference/answers/open-questions.md", "reference/answers/profiles/fintech.md", "reference/answers/profiles/product.md",
        "reference/answers/why-company.md", "reference/applicant-profile.toml", "reference/applications.csv",
        "reference/company-ratings.csv", "reference/confirmed-skills.md", "toolkit.toml",
    ]  # fmt: skip
    assert files["reference/applications.csv"].startswith("company,role,salary,applied,updated,status,url")
    assert files["reference/company-ratings.csv"].startswith("company,source,rating,reviews,checked,url,notes")
    assert "[profiles.default]" in files["toolkit.toml"] and "Umbrella Health" in files["reference/applications.csv"]
    assert files["base/Resume_Base.txt"].startswith("Jane Doe | ")  # the sample user's own files


def test_profile_answers_replace_the_shared_why_answer_for_their_profile():
    files = demo.vfs_files()
    shared = files["reference/answers/why-company.md"]
    title = '## Template: "Why do you want to work at <Company>?"'
    assert title in shared
    for name in ("product", "fintech"):
        override = files[f"reference/answers/profiles/{name}.md"]
        assert (
            title in override and override != shared and "Acme Analytics" in override
        )  # the same entry, another answer
    assert demo.PROFILE_ANSWERS.keys() <= set(demo.RUNS)  # only for profiles that exist


def test_a_handful_of_questions_wait_and_the_rest_are_already_answered():
    files = demo.vfs_files()
    queue, facts = files["reference/answers/open-questions.md"], files["reference/answers/facts.md"]
    waiting = [
        ln.split("|")[1].strip()
        for ln in queue.splitlines()
        if ln.startswith("| ") and "---" not in ln and "Question type" not in ln
    ]
    assert waiting == [
        "Reason for looking",
        "Failure / mistake",
        "Proudest project",
        "Other offers",
    ]  # four, not a wall
    assert queue.endswith("\n") and all(row in queue for row in demo.EXTRA_QUEUE)
    assert not set(waiting) & set(demo.ANSWERED)
    for kind, (wording, answer) in demo.ANSWERED.items():  # the rest are in the answer bank, in its own entry format
        assert f"## {kind}\nStatus: approved\nSeen as: {wording}\nAnswer: {answer}\n" in facts
        assert f"| {kind} |" not in queue
    sample = (demo.EXAMPLE_HOME / "reference" / "answers" / "facts.md").read_text()
    assert facts.startswith(sample.rstrip("\n"))  # what the sample had is untouched, the answers come after it
    assert 4 <= len(waiting) <= 5 and len(demo.ANSWERED) == 5


def test_every_card_knows_which_profiles_run_found_it():
    data = demo.from_profile({"jobs": [{"id": "a"}, {"id": "b"}], "runs": []}, "product")
    assert [j["profile"] for j in data["jobs"]] == ["product", "product"] and data["runs"] == []


def built_site(tmp_path, count=12):
    out = tmp_path / "site"
    homes = {"backend": make_home(tmp_path, "backend", dated(count))}
    assert demo.publish(homes, out, min_cards=1) == count
    return out


def test_a_good_site_passes_verification(tmp_path):
    assert demo.verify_site(built_site(tmp_path), min_cards=10) == []


def test_verification_names_what_is_wrong(tmp_path):
    out = built_site(tmp_path)
    (out / "data" / "runs.js").unlink()
    (out / "index.html").write_text("<html><head></head><body></body></html>")
    assert demo.verify_site(out) == ["missing data/runs.js"]
    out = built_site(tmp_path / "b")
    assert any("only 12 cards" in p for p in demo.verify_site(out, min_cards=50))


def test_verification_catches_long_descriptions_saved_postings_and_local_paths(tmp_path):
    out = built_site(tmp_path)
    day = sorted((out / "data").glob("2*.js"))[-1]  # the latest day: it has the most jobs, and this needs two
    text = day.read_text()
    data = json.loads(text.split(" = ", 2)[2].rstrip(";\n"))
    data["jobs"][0]["description"] = "x" * 400
    data["jobs"][1]["posting"] = "postings/a.md"
    day.write_text(demo.render_day(day.stem, data))
    (out / "data" / "settings.js").write_text("JOBWATCH.settings = {home: '/Users/someone/project'};\n")
    problems = demo.verify_site(out)
    assert any("descriptions longer than" in p for p in problems)
    assert any("points at saved postings" in p for p in problems)
    assert any("settings.js contains '/Users/'" in p for p in problems)


def test_publish_refuses_a_site_that_fails_verification_and_keeps_the_old_one(tmp_path):
    out = tmp_path / "site"
    out.mkdir()
    (out / "old.txt").write_text("keep")
    homes = {"backend": make_home(tmp_path, "backend", dated(3))}
    with pytest.raises(demo.SiteProblem) as e:
        demo.publish(homes, out, min_cards=10)
    assert "only 3 cards" in e.value.args[0][0] and (out / "old.txt").exists()
    assert not any(p.name.startswith("demo-site-") for p in tmp_path.iterdir())  # no half-built folder left behind


def test_the_demo_config_sets_only_what_differs_from_a_plugins_default():
    """A setting that restates its default shows as "Your settings" on the preferences page, so every row would look
    customised. Only what the sample user actually chose is written."""
    import tempfile
    import tomllib

    from rtk_core.testing import sandbox
    from rtk_outputs.settings_data import settings_data

    cfg = tomllib.loads((ROOT / "demo" / "toolkit.toml").read_text())
    schemas = settings_data(sandbox(Path(tempfile.mkdtemp())), {})["plugins"]
    restated = [
        f"{plugin}.{key}"
        for plugin, values in cfg["plugins"].items()
        for key, value in values.items()
        if key in (schemas.get(plugin) or {}).get("schema", {})
        and schemas[plugin]["schema"][key].get("default") == value
    ]
    assert restated == []
    assert cfg["plugins"]["remote"] == {
        "fully_remote_points": 15
    }  # a scoring preference of its own, so both labels show
    assert "React" in cfg["plugins"]["skills"]["my_skills"]  # and the sample user's own skills


def test_a_storybook_is_published_and_announced_only_when_given(tmp_path):
    site, built = tmp_path / "site", tmp_path / "built"
    site.mkdir()
    built.mkdir()
    (site / "index.html").write_text("<head>\n<title>x</title></head><body></body>")
    with pytest.raises(demo.SiteProblem):
        demo.add_storybook(site, built)
    assert "demo-storybook" not in (site / "index.html").read_text()
    (built / "index.html").write_text("<head></head>")
    demo.add_storybook(site, built)
    page = (site / "index.html").read_text()
    assert 'name="demo-storybook" content="storybook/index.html">\n</head>' in page
    assert (site / "storybook" / "index.html").read_text() == "<head></head>"


def test_the_listed_jobs_skills_are_published_without_their_posting_text(tmp_path):
    home = tmp_path / "backend"
    (home / "jobs" / "postings").mkdir(parents=True)
    (home / "jobs" / "postings" / "a.md").write_text(
        "# Engineer\n\nSecret words. Postgres, Kubernetes and Terraform.\n"
    )
    jobs = [
        {"id": "1", "title": "Engineer", "company": "Acme", "posting": "postings/a.md"},
        {"id": "2", "title": "Designer", "company": "Globex", "description": "Figma only"},
    ]
    got = demo.posting_skills({"backend": home}, {"backend": ("2026-01-01", {"jobs": jobs})})
    assert [(p["id"], [s[0] for s in p["skills"]]) for p in got] == [("1", ["Kubernetes", "PostgreSQL", "Terraform"])]
    assert "postgres" in dict(got[0]["skills"])["PostgreSQL"] and "Secret" not in str(got)
