"""What the preferences page (jobs/preferences.html) reads: data/settings.js.

    JOBWATCH.settings = {
      "generated": "2026-01-05T09:30:00",
      "config": "toolkit.toml",                 # the config's path inside the home folder
      "default_profile": "default",
      "plugins":  {name: {"kinds": [...], "description": str,
                          "schema": {key: spec},  # rtk_core.schema, with defaults
                          "base": {...}}},       # [plugins.<name>] as written
      "profiles": {name: {"own": {...},          # [profiles.<name>] as written
                          "chain": [name, parent, ...],
                          "sources": [...], "checks": [...], "scorers": [...]}},
      "templates": {"frontend": {"label", "help", "body"}},
      "skills": [[skill, cards], ...],           # skill names seen on saved cards
    }

Everything here is the user's own configuration: it lives in the git-ignored jobs
folder, like the rest of the page data.
"""

import datetime as dt
import json
import re
from collections import Counter

from rtk_core.plugins import PluginError, available, plugin_class
from rtk_core.schema import settings_schema
from rtk_core.util import write_atomic

# A starting point the page can copy into a new profile: frontend and full-stack roles
# first. It stores only what differs from the profile it extends.
FRONTEND_TEMPLATE = {
    "label": "Frontend-leaning",
    "help": "Frontend and full-stack roles first: a title bonus for them, points off backend-only "
    "roles, and common skills (Git, CI/CD, APIs) worth less than the rest of your stack.",
    "body": {
        "description": "Frontend-leaning: frontend and full-stack roles first",
        "plugins": {
            "title_bonus": {"patterns": [[r"(?i)(?:front[- ]?end|full[- ]?stack|\bUI\b)(?!.*\bback[- ]?end\b)", 5]]},
            "backend_focus": {"backend_only_penalty": 12, "mainly_backend_penalty": 6},
            "skills": {
                "common_skills": ["Git", "Docker", "CI/CD", "REST", "APIs", "SQL"],
                "common_points_each": 2,
            },
        },
    },
}
TEMPLATES = {"frontend": FRONTEND_TEMPLATE}
MAX_SKILLS = 400


def _chain(cfg, name):
    out, seen = [], set()
    while name and name not in seen and name in cfg.profiles:
        seen.add(name)
        out.append(name)
        name = (cfg.profiles[name] or {}).get("extends")
    return out


def _json_safe(value):
    return json.loads(json.dumps(value, default=str))


def settings_data(ctx, skills=None):
    cfg = ctx.config
    plugins: dict[str, dict] = {}
    for kind, name in sorted(available()):
        try:
            cls = plugin_class(kind, name)
            schema = settings_schema(cls)
        except (PluginError, ValueError):
            continue
        p = plugins.setdefault(name, {"kinds": [], "description": "", "schema": {}, "base": {}})
        p["kinds"].append(kind)
        p["description"] = p["description"] or getattr(cls, "description", "")
        for key, spec in schema.items():
            p["schema"].setdefault(key, spec)
    base = (cfg.data.get("plugins") or {}) if cfg else {}
    for name, section in base.items():
        plugins.setdefault(name, {"kinds": [], "description": "", "schema": {}, "base": {}})["base"] = section
    profiles = {}
    for name in cfg.profiles if cfg else []:
        try:
            resolved = cfg.profile(name)
        except Exception:  # a broken profile still shows, without its resolved lists
            resolved = {}
        profiles[name] = {
            "own": cfg.profiles[name] or {},
            "chain": _chain(cfg, name),
            **{k: resolved.get(k, []) for k in ("sources", "checks", "scorers", "outputs")},
        }
    ranked = Counter(skills or {}).most_common(MAX_SKILLS)
    return _json_safe(
        {
            "generated": dt.datetime.now().isoformat(timespec="seconds"),
            "config": "toolkit.toml",
            "default_profile": cfg.default_profile() if cfg else "default",
            "plugins": plugins,
            "profiles": profiles,
            "templates": TEMPLATES,
            "skills": [[k, n] for k, n in ranked],
        }
    )


def skills_index(path, label, views, days):
    """{day: {skill: cards}} kept in data/skills.json (like dates.json), so the page can
    suggest skill names seen on saved cards; returns the totals over the days kept."""
    try:
        index = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        index = {}
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", label):  # dry runs don't count
        c: Counter = Counter()
        for v in views:
            if v.get("status") in ("match", "less"):
                for s in set((v.get("skills") or []) + (v.get("lacking_skills") or [])):
                    if isinstance(s, str) and s.strip():
                        c[s.strip()] += 1
        index[label] = dict(sorted(c.items()))
    index = {d: v for d, v in index.items() if d in days}
    write_atomic(path, json.dumps(index, indent=1, sort_keys=True) + "\n")
    total: Counter = Counter()
    for counts in index.values():
        total.update(counts)
    return total
