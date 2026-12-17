"""Fit-score components. Each scorer adds (or subtracts) points and a reason;
the engine adds them in the profile's order and clamps the total to 0-100.
Settings: [plugins.<name>] in user/toolkit.toml (examples/user/toolkit.toml
explains each)."""

import re
from typing import Any

from rtk_core.api import Scorer

from .applied import Applied  # noqa: F401


class Salary(Scorer):
    name = "salary"
    description = "Points for the top of the salary range (neutral when not listed)"
    defaults = {"salary_points": 30, "salary_cap": 300000, "no_salary_points": 12}

    def score(self, view, job):
        s = self.settings
        if view["salary_high"]:
            pts = s["salary_points"] * min(view["salary_high"], s["salary_cap"]) / s["salary_cap"]
            return pts, [f"+{pts:.0f} salary (up to {view['salary_high'] // 1000}K)"]
        pts = s["no_salary_points"]
        return pts, [f"+{pts} salary not listed (neutral)"]


class Skills(Scorer):
    name = "skills"
    description = "Points per listed top skill that's one of your skills"
    defaults = {"my_skills": [], "skill_points_each": 6, "skill_points_max": 30}

    def setup(self):
        alts = "|".join(re.escape(x) for x in sorted(self.settings["my_skills"], key=len, reverse=True))
        self.rx = re.compile(r"(?<![\w])(?:" + alts + r")(?![\w])", re.I) if alts else re.compile(r"(?!x)x")

    def annotate(self, view, job):
        view["my_skills"] = [x for x in view["skills"] if self.rx.search(x)]

    def score(self, view, job):
        mine = view.get("my_skills") or [x for x in view["skills"] if self.rx.search(x)]
        pts = min(self.settings["skill_points_max"], self.settings["skill_points_each"] * len(mine))
        return pts, [
            f"+{pts} your stack in top skills: {', '.join(mine)}" if mine else "+0 none of your stack in top skills"
        ]


class Level(Scorer):
    name = "level"
    description = "Points for the title's level (first matching pattern wins)"
    defaults = {
        "level_points": [
            [r"(?i)\b(staff|principal|distinguished)\b", 15],
            [r"(?i)\b(lead|senior|sr\.?)\b", 10],
            [".*", 3],
        ]
    }

    def setup(self):
        self.levels = [(re.compile(rx), pts) for rx, pts in self.settings["level_points"]]

    def score(self, view, job):
        for rx, lv in self.levels:
            if rx.search(view["title"]):
                return lv, [f"+{lv} level"]
        return 0, []


class TitleBonus(Scorer):
    name = "title_bonus"
    description = "Extra points for title patterns (all matches add up)"
    defaults: dict[str, Any] = {"patterns": []}

    def setup(self):
        self.patterns = [(re.compile(rx), pts) for rx, pts in self.settings["patterns"]]

    def score(self, view, job):
        pts, why = 0, []
        for rx, p in self.patterns:
            m = rx.search(view["title"])
            if m:
                pts += p
                why.append(f"+{p} title ({m.group(0)})")
        return pts, why


class Industry(Scorer):
    name = "industry"
    description = "Extra points when the listing's industry tags match a pattern"
    defaults = {"pattern": "(?!x)x", "points": 5}

    def setup(self):
        self.rx = re.compile(self.settings["pattern"])

    def score(self, view, job):
        hit = next((x for x in view["industries"] if self.rx.search(x)), None)
        if hit:
            return self.settings["points"], [f"+{self.settings['points']} industry ({hit})"]
        return 0, []


class Remote(Scorer):
    name = "remote"
    description = "Points for fully remote (fewer for remote-or-hybrid)"
    defaults = {"fully_remote_points": 10, "other_remote_points": 4}

    def score(self, view, job):
        s = self.settings
        if re.fullmatch(r"\s*remote\s*", view["workplace"] or "", re.I):
            return s["fully_remote_points"], [f"+{s['fully_remote_points']} fully remote"]
        if view["workplace"]:
            return s["other_remote_points"], [f"+{s['other_remote_points']} {view['workplace'].lower()}"]
        return 0, []


class Freshness(Scorer):
    name = "freshness"
    description = "Points for jobs posted in the last few hours"
    defaults = {"fresh_hours": 6, "fresh_points": 5}

    def score(self, view, job):
        s = self.settings
        if view["age_minutes"] <= s["fresh_hours"] * 60:
            return s["fresh_points"], [f"+{s['fresh_points']} posted in the last {s['fresh_hours']}h"]
        return 0, []


class Warnings(Scorer):
    name = "warnings"
    description = "Points off per warning and per top skill that's a stack you lack"
    defaults = {"penalty_per_warning": 4, "penalty_per_lacking_skill": 4}

    def score(self, view, job):
        pts, why = 0, []
        for label, n, each in (
            ("warning", len(view["warnings"]), self.settings["penalty_per_warning"]),
            ("stack you lack in top skills", len(view["lacking_skills"]), self.settings["penalty_per_lacking_skill"]),
        ):
            if n:
                pts -= n * each
                why.append(f"−{n * each} {n} {label}{'s' if n > 1 and label == 'warning' else ''}")
        return pts, why


class RequiredSection(Scorer):
    name = "required_section"
    description = "Points off when the posting has no clear required section"
    defaults = {"penalty_no_required_section": 3}

    def score(self, view, job):
        if not view["has_required_section"]:
            p = self.settings["penalty_no_required_section"]
            return -p, [f"−{p} no clear required section"]
        return 0, []
