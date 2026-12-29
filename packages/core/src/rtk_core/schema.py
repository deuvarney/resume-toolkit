"""Plugin settings schema: what a form (the preferences page) and `toolkit check` need
to know about each setting.

A plugin may declare `settings_schema = {key: spec}`; every other key in its
`defaults` (and `extra_settings`) gets a spec inferred from the default's type.

    spec = {
        "type":     "bool" | "int" | "number" | "str" | "regex"
                    | "list[str]" | "list[number]" | "list[regex]" | "list"
                    | "table[regex]" | "table[str]" | "table" | "any",
        "label":    "Points per skill",          # optional, else from the key
        "help":     "one line for the form",     # optional
        "min": 0, "max": 100,                    # numbers (and list[number] items)
        "choices":  ["any", "remote", ...],      # str
        "advanced": True,                        # shown under "Advanced" (regexes, raw lists)
    }

Only *declared* types are enforced by `toolkit check`; inferred ones just shape the
form. The attribute is optional: PLUGIN_API is unchanged.
"""

import re
from typing import Any

TYPES = {
    "bool",
    "int",
    "number",
    "str",
    "regex",
    "list[str]",
    "list[number]",
    "list[regex]",
    "list",
    "table[regex]",
    "table[str]",
    "table",
    "any",
}


def infer(value: Any) -> str:
    """A spec type from a default value."""
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "regex" if value.startswith("(?") else "str"
    if isinstance(value, list):
        if value and all(isinstance(x, str) for x in value):
            return "list[str]"
        if value and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in value):
            return "list[number]"
        return "list"
    if isinstance(value, dict):
        return "table"
    return "any"


def label_of(key: str) -> str:
    return key.replace("_", " ").capitalize()


def settings_schema(cls) -> dict[str, dict[str, Any]]:
    """Every setting of a plugin class: declared specs over inferred ones, with
    `default`, `label` and `declared` filled in."""
    declared = getattr(cls, "settings_schema", None) or {}
    defaults = getattr(cls, "defaults", None) or {}
    keys = list(defaults) + [k for k in getattr(cls, "extra_settings", ()) if k not in defaults]
    keys += [k for k in declared if k not in keys]
    out: dict[str, dict[str, Any]] = {}
    for key in keys:
        spec: dict[str, Any] = {"type": infer(defaults[key]) if key in defaults else "any"}
        if spec["type"] in ("regex", "list", "table"):
            spec["advanced"] = True
        if key == "delay_seconds" and hasattr(cls, "min_delay"):  # a source's pacing floor
            spec["min"] = cls.min_delay
        mine = declared.get(key, {})
        if "type" in mine and mine["type"] != spec["type"] and "advanced" not in mine:
            spec.pop("advanced", None)  # inferred from a bare default ([] -> "list"); the declared type decides
        spec.update(mine)
        if told := (getattr(cls, "settings_help", None) or {}).get(key):
            spec["help"] = told
        if spec["type"] not in TYPES:
            raise ValueError(f"{getattr(cls, 'name', cls)}: setting {key!r} has unknown type {spec['type']!r}")
        spec.setdefault("label", label_of(key))
        spec["declared"] = key in declared
        if key in defaults:
            spec["default"] = defaults[key]
        out[key] = spec
    return out


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _regex_problem(x) -> str | None:
    if not isinstance(x, str):
        return "should be a pattern (text)"
    try:
        re.compile(x)
    except re.error as e:
        return f"isn't a valid pattern ({e})"
    return None


def _range(spec, x) -> str | None:
    if "min" in spec and x < spec["min"]:
        return f"is below the minimum {spec['min']}"
    if "max" in spec and x > spec["max"]:
        return f"is above the maximum {spec['max']}"
    return None


def value_problem(spec: dict[str, Any], value: Any) -> str | None:
    """Why `value` doesn't fit `spec` (None: fine)."""
    t = spec.get("type", "any")
    if t == "any":
        return None
    if t == "bool":
        return None if isinstance(value, bool) else "should be true or false"
    if t == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            return "should be a whole number"
        return _range(spec, value)
    if t == "number":
        return _range(spec, value) if _number(value) else "should be a number"
    if t == "str":
        if not isinstance(value, str):
            return "should be text"
        if spec.get("choices") and value not in spec["choices"]:
            return f"should be one of {', '.join(map(str, spec['choices']))}"
        return None
    if t == "regex":
        return _regex_problem(value)
    if t.startswith("list"):
        if not isinstance(value, list):
            return "should be a list"
        for i, x in enumerate(value):
            if t == "list[str]" and not isinstance(x, str):
                return f"item {i + 1} should be text"
            if t == "list[number]":
                if not _number(x):
                    return f"item {i + 1} should be a number"
                if bad := _range(spec, x):
                    return f"item {i + 1} {bad}"
            if t == "list[regex]" and (bad := _regex_problem(x)):
                return f"item {i + 1} {bad}"
        return None
    if t.startswith("table"):
        if not isinstance(value, dict):
            return "should be a table"
        for k, x in value.items():
            if t == "table[str]" and not isinstance(x, str):
                return f"{k} should be text"
            if t == "table[regex]" and (bad := _regex_problem(x)):
                return f"{k} {bad}"
        return None
    return None


def settings_problems(cls, settings: dict[str, Any], where: str) -> list[str]:
    """Declared settings whose value doesn't fit (what `toolkit check` reports)."""
    schema = settings_schema(cls)
    out = []
    for key, value in (settings or {}).items():
        spec = schema.get(key)
        if spec and spec["declared"] and (bad := value_problem(spec, value)):
            out.append(f"[{where}] {key} = {value!r}: {bad}")
    return out
