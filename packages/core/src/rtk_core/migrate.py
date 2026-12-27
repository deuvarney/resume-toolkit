"""Config migrations: older config layouts -> the current CONFIG_VERSION.

    uv run toolkit migrate <old file>     writes user/toolkit.toml (never overwrites)

Version 0 was the job watcher's single rules file (reference/jobwatch_rules.toml,
before plugins). Each future layout change adds a step here, so an old config
is always upgraded the same tested way (see VERSIONING.md).
"""

import re

from . import CONFIG_VERSION

ALL_SCORERS = [
    "salary",
    "skills",
    "level",
    "title_bonus",
    "industry",
    "remote",
    "freshness",
    "warnings",
    "applied",
    "required_section",
    "company_signals",
]


# The pre-plugin layout read one listing site; its settings move to this source
# plugin's section. Rename the section and the profile's source to the plugin you use.
LEGACY_SOURCE = "listing"


def from_v0(old):
    """The pre-plugin jobwatch_rules.toml (dict) -> a version 1 config (dict)."""
    rec = old.get("recommend", {})
    pick = lambda d, *keys: {k: d[k] for k in keys if k in d}  # noqa: E731
    stack = dict(old.get("stack", {}))
    stack["headings"] = old.get("headings", {})
    applied = dict(old.get("applied", {}))
    if "applied_before_penalty" in rec:
        applied["applied_before_penalty"] = rec["applied_before_penalty"]
    plugins = {
        LEGACY_SOURCE: {
            **pick(old.get("source", {}), "list_url", "default_days"),
            **pick(old.get("pacing", {}), "delay_seconds", "backoff_seconds", "max_requests", "max_pages"),
        },
        "title": old.get("titles", {}),
        "us_location": old.get("location", {}),
        "stack": stack,
        "eligibility": {
            "profile": "reference/applicant-profile.toml",
            **pick(old.get("eligibility", {}), "enabled", "reject_excluded"),
        },
        "salary": pick(rec, "salary_points", "salary_cap", "no_salary_points"),
        "skills": pick(rec, "my_skills", "skill_points_each", "skill_points_max"),
        "level": pick(rec, "level_points"),
        "title_bonus": {"patterns": rec.get("title_bonus", [])},
        "industry": {
            k2: rec[k1]
            for k1, k2 in (("industry_bonus_pattern", "pattern"), ("industry_bonus_points", "points"))
            if k1 in rec
        },
        "remote": pick(rec, "fully_remote_points", "other_remote_points"),
        "freshness": pick(rec, "fresh_hours", "fresh_points"),
        "warnings": pick(rec, "penalty_per_warning", "penalty_per_lacking_skill"),
        "required_section": pick(rec, "penalty_no_required_section"),
        "applied": applied,
        "company_signals": old.get("company_signals", {}),
    }
    return {
        "config_version": CONFIG_VERSION,
        "jobwatch": {"profile": "default", "forget_after_days": old.get("dedupe", {}).get("forget_after_days", 120)},
        "profiles": {
            "default": {
                "description": "Your listing site; every check and scorer; results page + report",
                "sources": [LEGACY_SOURCE],
                "checks": ["title", "us_location", "stack", "eligibility"],
                "scorers": ALL_SCORERS,
                "outputs": ["viewer", "report"],
            }
        },
        "documents": {
            "resume_format": "classic",
            "letter_format": "classic_letter",
            "renderers": ["html", "pdf", "png", "markdown"],
            "linters": ["structure", "length", "wording", "opening_verbs", "tails"],
        },
        "plugins": {k: v for k, v in plugins.items() if v},
    }


def changelog(old_text):
    """The CHANGELOG comment block of an old file, to carry over."""
    m = re.search(r"^# -+ CHANGELOG\n(.*?)^# -{20,}\n", old_text, re.M | re.S)
    return m.group(1) if m else ""


# ------------------------------------------------------------------ TOML writer
_BARE = re.compile(r"^[A-Za-z0-9_-]+$")


def _key(k):
    return k if _BARE.match(k) else '"' + k.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        if "'" not in v and "\n" not in v:
            return "'" + v + "'"  # literal string: regex backslashes stay as written
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, list):
        inner = ", ".join(_value(x) for x in v)
        if len(inner) <= 90 or not all(isinstance(x, str) for x in v):
            return "[" + inner + "]"
        lines, cur = [], ""
        for x in v:
            part = _value(x) + ", "
            if len(cur) + len(part) > 88:
                lines.append(cur.rstrip())
                cur = ""
            cur += part
        lines.append(cur.rstrip().rstrip(","))
        return "[\n  " + "\n  ".join(lines) + "\n]"
    raise TypeError(f"can't write {type(v).__name__} to TOML")


def dump(data, header=""):
    """dict -> TOML text (tables for dicts, inline values for everything else)."""
    out = [header.rstrip("\n")] if header else []

    def table(prefix, d):
        scalars = {k: v for k, v in d.items() if not isinstance(v, dict)}
        tables = {k: v for k, v in d.items() if isinstance(v, dict)}
        if prefix and (scalars or not tables):
            out.append("")
            out.append(f"[{prefix}]")
        for k, v in scalars.items():
            out.append(f"{_key(k)} = {_value(v)}")
        for k, v in tables.items():
            table(f"{prefix}.{_key(k)}" if prefix else _key(k), v)

    table("", data)
    return "\n".join(out).lstrip("\n") + "\n"
