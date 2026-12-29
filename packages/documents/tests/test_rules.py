"""Resume profiles: the shipped ones load, a document follows its choice, and your own save only what differs."""

import shutil
import tomllib
from pathlib import Path

import pytest

from rtk_core.api import Context
from rtk_core.paths import Paths
from rtk_documents import cli, rules
from rtk_documents.parse import parse_letter, parse_resume

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def ctx(tmp_path):
    home = tmp_path / "home"
    shutil.copytree(ROOT / "examples" / "user", home)
    return Context(Paths(home=home, repo=ROOT))


def test_every_shipped_profile_is_valid_and_says_where_it_came_from(ctx):
    found, problems = rules.catalog(ctx)
    assert not problems and len(found) >= 20
    assert {p["doc_type"] for p in found.values()} == {"resume", "letter"}
    assert all("rtk-rules-default" in p["source_label"] and not p["editable"] for p in found.values())


def test_a_chosen_profile_changes_what_the_checker_reports(ctx):
    path = ctx.paths.home / "base" / "Resume_Base.txt"
    doc = parse_resume(path.read_text())
    docs = dict(cli.DEFAULTS)
    assert rules.resolve(ctx, path, "resume") is None
    rules.assign(ctx, "base/Resume_Base.txt", "default/classic-one-page")
    profile = rules.resolve(ctx, path, "resume")
    profile = {**profile, "rules": {**profile["rules"], "summary_chars": 10}}
    issues = cli.lint(ctx, docs, doc, cli.create("format", "classic", ctx), profile=profile)
    assert [i for i in issues if i.where == "SUMMARY"]
    with pytest.raises(rules.RulesError):
        rules.resolve(ctx, path, "letter", "default/classic-one-page")


def test_your_own_rules_keep_only_the_difference(ctx):
    base = rules.catalog(ctx)[0]["default/ats-plain"]
    pid = rules.save(ctx, "My plain one", base["id"], {**base["rules"], "pages": 2}, base["design"])
    saved = tomllib.loads((ctx.paths.home / "rules" / "my-plain-one.toml").read_text())
    assert pid == "mine/my-plain-one" and saved["rules"] == {"pages": 2} and "design" not in saved
    mine = rules.catalog(ctx)[0][pid]
    assert mine["editable"] and mine["design"] == base["design"] and mine["rules"]["pages"] == 2
    with pytest.raises(rules.RulesError):
        rules.save(ctx, "My plain one", base["id"], {}, {})
    rules.save(ctx, "My plain one", pid, {"tone": 'say "what"'}, {"accent": "#112233"}, overwrite=True)
    again = rules.catalog(ctx)[0][pid]
    assert again["rules"]["pages"] == 2 and again["rules"]["tone"] == 'say "what"' and again["extends"] == base["id"]


@pytest.mark.parametrize("design", [{"accent": "red}body{"}, {"font": 'x";}'}, {"bullet": '"'}, {"nope": 1}])
def test_design_values_that_could_break_out_of_the_page_are_refused(ctx, design):
    with pytest.raises(rules.RulesError):
        rules.save(ctx, "bad", "default/classic-one-page", {}, design)


def test_letter_rules_count_words_and_bullets(ctx):
    letter = parse_letter((ctx.paths.home / "base" / "CoverLetter_Base.txt").read_text())
    counts = rules.letter_counts(letter)
    issues = rules.letter_issues(letter, {"max_words": counts["words"] - 1, "bullets_max": 0})
    assert {i.where for i in issues} >= {"words"} and counts["paragraphs"] >= 1
