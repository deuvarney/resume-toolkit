"""rtk_core.schema: settings specs declared by plugins or inferred from their defaults,
and the type checks `toolkit check` makes with them (#73)."""

import copy

import pytest

from rtk_core.api import Scorer
from rtk_core.cli import type_problems
from rtk_core.config import Config
from rtk_core.schema import infer, settings_problems, settings_schema, value_problem
from rtk_core.testing import sample_config


class Demo(Scorer):
    name = "demo"
    defaults = {
        "points": 5,
        "ratio": 0.5,
        "on": True,
        "words": ["a"],
        "pattern": "(?i)x",
        "label": "hi",
        "pairs": [[1, 2]],
    }
    settings_schema = {
        "points": {"type": "int", "min": 0, "max": 10, "label": "Points"},
        "mode": {"type": "str", "choices": ["a", "b"]},
    }
    extra_settings = ("optional_thing",)


def test_declared_specs_win_and_the_rest_are_inferred():
    s = settings_schema(Demo)
    assert s["points"] == {"type": "int", "min": 0, "max": 10, "label": "Points", "declared": True, "default": 5}
    assert s["mode"]["declared"] and "default" not in s["mode"]  # declared without a default
    assert [s[k]["type"] for k in ("ratio", "on", "words", "pattern", "label", "pairs")] == [
        "number",
        "bool",
        "list[str]",
        "regex",
        "str",
        "list",
    ]
    assert s["pattern"]["advanced"] and s["pairs"]["advanced"] and not s["words"].get("advanced")
    assert s["optional_thing"] == {"type": "any", "label": "Optional thing", "declared": False}
    assert not s["ratio"]["declared"]


def test_a_declared_type_drops_the_advanced_flag_inferred_from_a_bare_default():
    class Lists(Scorer):
        name = "lists"
        defaults = {"names": [], "kept": [], "raw": []}
        settings_schema = {"names": {"type": "list[str]"}, "kept": {"type": "list[str]", "advanced": True}}

    s = settings_schema(Lists)
    assert not s["names"].get("advanced")  # [] inferred "list" (advanced); declared list[str] decides
    assert s["kept"]["advanced"] and s["raw"]["advanced"]  # said so, or nothing declared


def test_infer():
    assert (infer(1), infer(1.0), infer(False), infer([1.5, 2]), infer({}), infer(None)) == (
        "int",
        "number",
        "bool",
        "list[number]",
        "table",
        "any",
    )


def test_a_sources_pacing_floor_is_its_minimum():
    from rtk_source_kit import FeedSource

    class Feed(FeedSource):
        name = "feedx"
        min_delay = 2.5

    assert settings_schema(Feed)["delay_seconds"]["min"] == 2.5


def test_an_unknown_type_is_a_plugin_bug():
    class Bad(Scorer):
        name = "bad"
        settings_schema = {"x": {"type": "colour"}}

    with pytest.raises(ValueError):
        settings_schema(Bad)


@pytest.mark.parametrize(
    "spec, value, ok",
    [
        ({"type": "int", "min": 0}, 3, True),
        ({"type": "int", "min": 0}, -1, False),
        ({"type": "int"}, True, False),  # a bool isn't a number here
        ({"type": "int"}, 2.5, False),
        ({"type": "number", "max": 1}, 0.5, True),
        ({"type": "str", "choices": ["any", "us"]}, "eu", False),
        ({"type": "regex"}, "(?i)ok", True),
        ({"type": "regex"}, "(unclosed", False),
        ({"type": "list[str]"}, ["a", 1], False),
        ({"type": "list[number]", "min": 1}, [1.5, 0.5], False),
        ({"type": "list[regex]"}, ["a", "("], False),
        ({"type": "table[regex]"}, {"Go": "(?i)\\bgo\\b"}, True),
        ({"type": "table[regex]"}, {"Go": "("}, False),
        ({"type": "any"}, object(), True),
    ],
)
def test_value_problem(spec, value, ok):
    assert (value_problem(spec, value) is None) is ok


def test_only_declared_settings_are_checked():
    assert settings_problems(Demo, {"points": 99, "ratio": "not a number"}, "plugins.demo") == [
        "[plugins.demo] points = 99: is above the maximum 10"
    ]


def test_toolkit_check_reports_badly_typed_settings_in_plugins_and_profiles():
    assert type_problems(sample_config()) == []
    data = copy.deepcopy(sample_config().data)
    data["plugins"].setdefault("skills", {})["skill_points_each"] = "six"
    data["profiles"]["strict-stack"]["plugins"]["skills"]["common_points_each"] = -2
    got = type_problems(Config(data, sample_config().path))
    assert got == [
        "[plugins.skills] skill_points_each = 'six': should be a whole number",
        "[profiles.strict-stack.plugins.skills] common_points_each = -2: is below the minimum 0",
    ]
