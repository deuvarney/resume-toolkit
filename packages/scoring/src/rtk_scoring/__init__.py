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
    description = (
        "Points per listed top skill that's one of your skills (from the posting when a job has no skill tags)"
    )
    defaults = {
        "my_skills": [],
        "skill_points_each": 6,
        "skill_points_max": 30,
        # a job with no skill tags (some sources have none): find your skills in its description
        "from_description": True,
    }

    def setup(self):
        alts = "|".join(re.escape(x) for x in sorted(self.settings["my_skills"], key=len, reverse=True))
        self.rx = re.compile(r"(?<![\w])(?:" + alts + r")(?![\w])", re.I) if alts else re.compile(r"(?!x)x")
        self.each = [
            (x, re.compile(r"(?<![\w])" + re.escape(x) + r"(?![\w])", re.I)) for x in self.settings["my_skills"]
        ]

    def annotate(self, view, job):
        if not view["skills"] and self.settings["from_description"] and view.get("description"):
            text = view["description"]
            view["skills"] = [name for name, rx in self.each if rx.search(text)]
            view["skills_from"] = "description"
        view["my_skills"] = [x for x in view["skills"] if self.rx.search(x)]

    def score(self, view, job):
        mine = view.get("my_skills") or [x for x in view["skills"] if self.rx.search(x)]
        pts = min(self.settings["skill_points_max"], self.settings["skill_points_each"] * len(mine))
        where = "the posting" if view.get("skills_from") == "description" else "top skills"
        return pts, [
            f"+{pts} your stack in {where}: {', '.join(mine)}" if mine else f"+0 none of your stack in {where}"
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


# "Frontend: React 19, React Router 7, Tailwind" -- a short label, a colon, then 3+ separators
TOOLS_LINE = re.compile(r"^\W*[\w&/ .-]{1,30}:\s*(?:[^,|]*[,|]){3}")


class BackendFocus(Scorer):
    name = "backend_focus"
    description = "A few points off when the job is mainly or only backend engineering"
    defaults = {
        # a title like this says backend...
        "backend_title": r"(?i)\b(back[- ]?end|server[- ]side)\b",
        # ...unless it also promises more than backend
        "broad_title": r"(?i)\b(full[- ]?stack|front[- ]?end|ui|ux|web|mobile|product engineer)\b",
        # a posting that says "we're hiring a backend engineer" counts as a backend title, whatever the title says
        "backend_role_statement": r"(?i)\b(?:hiring|looking for|seeking|as)\s+(?:an?\s+)?"
        r"(?:(?:senior|staff|principal|lead|sr\.?)\s+)*(?:back[- ]?end|server[- ]side)\s+(?:software\s+)?engineers?\b"
        r"|\ban?\s+back[- ]?end engineer who\b",
        # what counts as a backend / frontend mention in the posting and its top skills
        "backend_terms": r"(?i)\b(back[- ]?end|server[- ]side)\b",
        "frontend_terms": r"(?i)\b(front[- ]?end|full[- ]?stack|react|vue|angular|svelte|next\.?js|css|html|ui|"
        r"user interfaces?|web app(lication)?s?|design systems?)\b",
        # the title or the posting says the role leans backend: mainly backend, however much
        # frontend it mentions. Title: "Full Stack Engineer (Back End)", "(Backend leaning)"
        "backend_lean_title": r"(?i)\((?:back[- ]?end|server[- ]side)\b[^)]*\)"
        r"|\bback[- ]?end[- ](?:focused|heavy|leaning|oriented)\b",
        # posting: the phrase has to describe the role ("a backend-focused engineer", "a
        # backend-leaning full-stack role", "80/20 backend"), not a team or a tool
        "backend_lean_posting": r"(?i)\bback[- ]?end[- ](?:focused|heavy|leaning|oriented)\s+(?:full[- ]?stack\s+)?"
        r"(?:role|position|engineer|developer|individual contributor)\b|\b\d{2}/\d{2},?\s+back[- ]?end\b",
        "min_frontend_mentions": 2,  # fewer than this = no real frontend work in the posting
        "mixed_frontend_mentions": 6,  # this many or more = a mixed role, whatever the title says
        "min_backend_mentions": 3,  # a neutral title needs this many backend mentions to count
        "backend_only_penalty": 6,  # backend title, (almost) no frontend in the posting
        "mainly_backend_penalty": 3,  # backend title with some frontend, or a neutral title on a backend posting
    }

    def setup(self):
        s = self.settings
        self.title_rx, self.broad_rx = re.compile(s["backend_title"]), re.compile(s["broad_title"])
        self.be_rx, self.fe_rx = re.compile(s["backend_terms"]), re.compile(s["frontend_terms"])
        self.statement_rx = re.compile(s["backend_role_statement"])
        self.lean_title_rx, self.lean_posting_rx = (
            re.compile(s["backend_lean_title"]),
            re.compile(s["backend_lean_posting"]),
        )

    def mentions(self, view):
        """Backend and frontend mentions. Lists of tools (labelled lines like "Frontend: React,
        Tailwind, Radix", and the top-skills tags) add one frontend mention at most, all together."""
        be = fe = in_lists = 0
        for line in (view.get("description") or "").splitlines():
            be += len(self.be_rx.findall(line))
            n = len(self.fe_rx.findall(line))
            if TOOLS_LINE.match(line):
                in_lists += n
            else:
                fe += n
        skills = " · ".join(view.get("skills") or [])
        be += len(self.be_rx.findall(skills))
        in_lists += len(self.fe_rx.findall(skills))
        return be, fe + min(in_lists, 1)

    def score(self, view, job):
        s, title = self.settings, view.get("title") or ""
        statement = self.statement_rx.search(view.get("description") or "")
        pts, why = self._shape(view, title, statement)
        lean = self.lean_title_rx.search(title) or self.lean_posting_rx.search(view.get("description") or "")
        if lean and pts > -s["mainly_backend_penalty"]:  # never softens a backend-only penalty
            p = s["mainly_backend_penalty"]
            return -p, [f"−{p} role leans backend (“{lean.group(0)}”)"]
        return pts, why

    def _shape(self, view, title, statement):
        s = self.settings
        if self.broad_rx.search(title) and not statement:
            return 0, []
        be, fe = self.mentions(view)
        has_text = bool(view.get("description"))
        if has_text and fe >= s["mixed_frontend_mentions"]:
            return 0, []
        if statement and not self.title_rx.search(title):
            p = s["backend_only_penalty"] if fe < s["min_frontend_mentions"] else s["mainly_backend_penalty"]
            return -p, [f"−{p} posting hires a backend engineer (“{statement.group(0)}”; {fe} frontend mentions)"]
        if self.title_rx.search(title):
            if has_text and fe < s["min_frontend_mentions"]:
                p = s["backend_only_penalty"]
                return -p, [f"−{p} backend-only role (title, and {fe} frontend mentions in the posting)"]
            p = s["mainly_backend_penalty"]
            return -p, [f"−{p} backend title" + (f" ({fe} frontend mentions in the posting)" if has_text else "")]
        if be >= s["min_backend_mentions"] and fe < s["min_frontend_mentions"]:
            p = s["mainly_backend_penalty"]
            return -p, [f"−{p} mainly backend posting ({be} backend, {fe} frontend mentions)"]
        return 0, []
