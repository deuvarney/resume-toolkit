"""Fit-score components. Each scorer adds (or subtracts) points and a reason;
the engine adds them in the profile's order and clamps the total to 0-100.
Settings: [plugins.<name>] in user/toolkit.toml (examples/user/toolkit.toml
explains each)."""

import re
from typing import Any

from rtk_core.api import Scorer
from rtk_core.plugins import PluginError

from .applied import Applied  # noqa: F401


class Salary(Scorer):
    settings_help = {
        "salary_points": "Points a job earns when its top salary reaches the cap below; lower salaries earn a proportional share.",
        "salary_cap": "The salary that earns all the salary points. Raising it spreads scores further among high salaries.",
        "no_salary_points": "Points for a posting that lists no salary, so it is neither rewarded nor buried.",
    }
    name = "salary"
    description = "Points for the top of the salary range (neutral when not listed)"
    settings_schema = {
        "salary_points": {
            "type": "int",
            "min": 0,
            "max": 100,
            "label": "Points for a top salary",
            "help": "Given at the salary cap; less in proportion below it",
        },
        "salary_cap": {"type": "int", "min": 1, "label": "Salary that earns all the points"},
        "no_salary_points": {"type": "int", "min": 0, "max": 100, "label": "Points when no salary is listed"},
    }
    defaults = {"salary_points": 30, "salary_cap": 300000, "no_salary_points": 12}

    def score(self, view, job):
        s = self.settings
        if view["salary_high"]:
            pts = s["salary_points"] * min(view["salary_high"], s["salary_cap"]) / s["salary_cap"]
            return pts, [f"+{pts:.0f} salary (up to {view['salary_high'] // 1000}K)"]
        pts = s["no_salary_points"]
        return pts, [f"+{pts} salary not listed (neutral)"]


# Languages, frameworks, databases and clouds a posting may name, yours or not: how
# many it names decides whether its stack is "barely named" (few_tools_points).
KNOWN_TOOLS = [
    "React",
    "Angular",
    "Vue",
    "Svelte",
    "Next.js",
    "Nuxt",
    "Redux",
    "TypeScript",
    "JavaScript",
    "Node.js",
    "Python",
    "Django",
    "Flask",
    "FastAPI",
    "Java",
    "Spring Boot",
    "Kotlin",
    "Scala",
    "Golang",
    "Rust",
    "Ruby",
    "Rails",
    "PHP",
    "Laravel",
    "C#",
    ".NET",
    "C++",
    "Swift",
    "Elixir",
    "Clojure",
    "GraphQL",
    "PostgreSQL",
    "Postgres",
    "MySQL",
    "MongoDB",
    "DynamoDB",
    "Redis",
    "Cassandra",
    "Elasticsearch",
    "Snowflake",
    "BigQuery",
    "Kafka",
    "Spark",
    "Airflow",
    "AWS",
    "Azure",
    "GCP",
    "Google Cloud",
    "Kubernetes",
    "Terraform",
    "Lambda",
    "React Native",
    "Flutter",
    "Tailwind",
]


def word_rx(names, flags=re.I):
    alts = "|".join(re.escape(x) for x in sorted(names, key=len, reverse=True))
    return re.compile(r"(?<![\w.#+])(?:" + alts + r")(?![\w#+])", flags) if alts else re.compile(r"(?!x)x")


def tool_key(name):
    """One tool however it is written: "Node" and "Node.js", "Postgres" and "PostgreSQL"."""
    low = name.lower().removesuffix(".js")
    return {"postgres": "postgresql"}.get(low, low)


def once(names):
    """`names` with each tool once, under the first spelling given."""
    found: dict[str, str] = {}
    for name in names:
        found.setdefault(tool_key(name), name)
    return list(found.values())


class Skills(Scorer):
    settings_help = {
        "my_skills": "The technologies you have. Each one a posting names adds points; they are matched as whole words in any case.",
        "skill_points_each": "Points for each of your skills a job names, up to the maximum below.",
        "skill_points_max": "The most points skills can add to one job, so a long keyword list cannot dominate the score.",
        "from_description": "When a job has no skill tags, search its description for your skills.",
        "common_skills": "Skills nearly every posting names (Git, CI/CD, APIs). They show on the card but earn the smaller points below.",
        "common_points_each": "Points for each common skill. 0 means they count for nothing.",
        "few_tools_threshold": "A posting naming fewer technologies than this is treated as written in prose, and may get the floor below.",
        "few_tools_points": "The least stack points a prose posting gets when it names nothing you lack. 0 turns this off.",
        "known_tools": "The technology names counted to decide whether a posting's stack is barely named.",
    }
    name = "skills"
    description = (
        "Points per listed top skill that's one of your skills (from the posting when a job has no skill tags)"
    )
    settings_schema = {
        "my_skills": {"type": "list[str]", "label": "Skills you have", "help": "Matched as whole words, any case"},
        "skill_points_each": {"type": "int", "min": 0, "max": 30, "label": "Points per skill"},
        "skill_points_max": {"type": "int", "min": 0, "max": 100, "label": "Most stack points a job can get"},
        "from_description": {"type": "bool", "label": "Find skills in the posting when it has no skill tags"},
        "common_skills": {
            "type": "list[str]",
            "label": "Common skills",
            "help": "Shown on the card, worth the points below instead (Git, CI/CD, APIs...)",
        },
        "common_points_each": {"type": "int", "min": 0, "max": 30, "label": "Points per common skill"},
        "few_tools_threshold": {
            "type": "int",
            "min": 0,
            "max": 50,
            "label": "A posting names fewer tools than",
            "help": "With few_tools_points: a prose posting's neutral stack floor",
        },
        "few_tools_points": {"type": "int", "min": 0, "max": 100, "label": "Stack floor for prose postings (0 = off)"},
        "known_tools": {"type": "list[str]", "advanced": True, "label": "Technologies counted as named tools"},
    }
    defaults: dict[str, Any] = {
        "my_skills": [],
        "skill_points_each": 6,
        "skill_points_max": 30,
        # a job with no skill tags (some sources have none): find your skills in its description
        "from_description": True,
        # skills almost every posting names (Git, CI/CD, APIs): shown on the card, worth
        # common_points_each instead of skill_points_each. Empty = every skill counts the same.
        "common_skills": [],
        "common_points_each": 0,
        # a posting that names fewer than few_tools_threshold technologies of any kind
        # (yours or not, common skills not counted), none of them a dealbreaker or a
        # skill you lack, gets at least few_tools_points for stack. Only jobs whose skills
        # come from the description (no skill tags from the source). 0 = off.
        "few_tools_threshold": 4,
        "few_tools_points": 0,
        "known_tools": KNOWN_TOOLS,
    }

    def setup(self):
        s = self.settings
        self.rx = word_rx(s["my_skills"])
        self.each = [(x, word_rx([x])) for x in s["my_skills"]]
        self.common = {x.lower() for x in s["common_skills"]}
        self.tools = [(x, word_rx([x], 0)) for x in s["known_tools"]]  # as written: "Spring Boot", not "spring"
        stack = self.ctx.config.plugin_settings("stack") if self.ctx and self.ctx.config else {}
        avoid = {**stack.get("dealbreakers", {}), **stack.get("less_preferred", {})}
        self.avoid = [re.compile(rx) for rx in avoid.values()]

    def annotate(self, view, job):
        if not view["skills"] and self.settings["from_description"] and view.get("description"):
            text = view["description"]
            view["skills"] = once(name for name, rx in self.each if rx.search(text))
            view["skills_from"] = "description"
        view["my_skills"] = [x for x in view["skills"] if self.rx.search(x)]

    def tools_named(self, view, mine):
        """Distinct technologies the posting names (yours and others), common skills left out."""
        text = view.get("description") or ""
        named = {tool_key(x) for x in mine if x.lower() not in self.common}
        named |= {tool_key(x) for x, rx in self.tools if x.lower() not in self.common and rx.search(text)}
        return named

    def score(self, view, job):
        s = self.settings
        mine = view.get("my_skills") or [x for x in view["skills"] if self.rx.search(x)]
        counted = once(x for x in mine if x.lower() not in self.common)  # a source's own tags can repeat a tool
        common = once(x for x in mine if x.lower() in self.common)
        raw = s["skill_points_each"] * len(counted) + s["common_points_each"] * len(common)
        pts = min(s["skill_points_max"], raw)
        where = "the posting" if view.get("skills_from") == "description" else "top skills"
        also = f" (also: {', '.join(common)})" if common else ""
        if counted:
            why = f"+{pts:g} your stack in {where}: {', '.join(counted)}{also}"
        elif common:
            why = f"+{pts:g} only common skills in {where}: {', '.join(common)}"
        else:
            why = f"+0 none of your stack in {where}"
        floor = s["few_tools_points"]
        text = view.get("description") or ""
        # only for a posting read as text: a source's skill tags already name the stack
        if floor and pts < floor and text and view.get("skills_from") == "description":
            named = self.tools_named(view, mine)
            lacking = view.get("lacking_skills") or view.get("lacking_stacks") or view.get("warnings")
            if len(named) < s["few_tools_threshold"] and not lacking and not any(rx.search(text) for rx in self.avoid):
                return floor, [f"+{floor:g} stack barely named (neutral; {len(named)} tools named){also}"]
        return pts, [why]


class Level(Scorer):
    settings_help = {
        "level_points": "[pattern, points] rows read against the title; the first that matches wins. Reorder or change points to favor the levels you want.",
    }
    name = "level"
    description = "Points for the title's level (first matching pattern wins)"
    settings_schema = {
        "level_points": {
            "type": "list",
            "advanced": True,
            "label": "Level patterns and their points",
            "help": "[pattern, points] pairs; the first that matches the title wins",
        }
    }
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
    settings_help = {
        "patterns": "[pattern, points] rows read against the title. Every row that matches adds its points; use negative points to push titles down.",
    }
    name = "title_bonus"
    description = "Extra points for title patterns (all matches add up)"
    settings_schema = {
        "patterns": {
            "type": "list",
            "advanced": True,
            "label": "Title patterns and their points",
            "help": "[pattern, points] pairs; every match adds up",
        }
    }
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
    settings_help = {
        "pattern": "A pattern naming the industries you want, such as health or fintech. A match on the job's industry adds the points below.",
        "points": "Points added when a job is in an industry you prefer.",
        "from_description": "For a posting with no industry tags, look for your pattern in the company's introduction.",
        "intro_lines": "How many lines count as the introduction when a posting has no role heading to end it.",
        "role_heading": "A pattern for the heading where the introduction ends and the role begins.",
        "skip_lines": "A pattern for lines that do not describe the company (benefits, pay, legal notices); they are ignored.",
        "ignore_words": "Matched words that never mean the company's industry, such as 'healthy' in 'a healthy balance'.",
        "weak_words": "Words that often describe the job or a perk. They count only with a company cue nearby.",
        "company_cue": "A pattern for wording that shows a sentence is about the company ('we are', 'a leading').",
    }
    name = "industry"
    description = "Extra points when the listing's industry tags match a pattern (or, with no tags, its company intro)"
    settings_schema = {
        "pattern": {"type": "regex", "advanced": True, "label": "Industries you prefer (pattern)"},
        "points": {"type": "int", "min": 0, "max": 50, "label": "Points for a preferred industry"},
        "from_description": {"type": "bool", "label": "No industry tags: look in the company's intro"},
        "intro_lines": {"type": "int", "min": 1, "max": 100, "advanced": True},
    }
    defaults = {
        "pattern": "(?!x)x",
        "points": 5,
        # a job with no industry tags: look for the pattern in the company's own intro
        # (the description before the first role heading, else its first intro_lines lines)
        "from_description": False,
        "intro_lines": 8,
        "role_heading": r"(?i)^\W*(about (the|this) (role|position|job|opportunity)|the (role|position|opportunity)|"
        r"(what|who) you('ll| will)|your (role|impact|responsibilities)|responsibilities|in this role|the team|"
        r"job (summary|description)|role (summary|overview)|position (summary|overview)|requirements|qualifications)\b",
        # lines that don't describe the company: benefits, pay, legal notices
        "skip_lines": r"(?i)benefit|insurance (plan|coverage|options)|medical, dental|dental|401\(?k|\bpto\b|"
        r"paid (time|leave|parental)|stipend|wellness|well-being|equal (employment )?opportunit|\beeo\b|"
        r"disabilit|veteran|accommodat|e-verify|background check|salary|compensation|pay range|\$\d|"
        r"privacy|recruit(ing|ment) (fraud|scam)|security clearance|\bfraud\b|\bscam|never ask|"
        r"work-life|contractor|job type",
        # matched words that never mean the company's industry ("a healthy work-life balance")
        "ignore_words": r"(?i)^(healthy|healthier|healthiest|healthily|financially)$",
        # words that often describe the job or a perk, not the company: they count only with a
        # company cue within 25 characters ("identity security solutions", "insurance companies")
        "weak_words": r"(?i)^(security|payments?|insurance)$",
        "company_cue": r"(?i)\b(we are|we're|is an?|is the|are an?|leader|leading|compan(y|ies)|platform|solutions|"
        r"provider|mission|helping|serv(e|es|ing)|industry|institutions|carriers?|firm)\b",
    }

    def setup(self):
        s = self.settings
        self.rx = re.compile(s["pattern"])
        self.heading_rx, self.skip_rx = re.compile(s["role_heading"]), re.compile(s["skip_lines"])
        self.ignore_rx, self.weak_rx = re.compile(s["ignore_words"]), re.compile(s["weak_words"])
        self.cue_rx = re.compile(s["company_cue"])

    def intro(self, text):
        lines = [ln.strip().lstrip("#•-* ").strip() for ln in text.splitlines()]
        lines = [ln for ln in lines if ln]
        cut = next((i for i, ln in enumerate(lines) if self.heading_rx.search(ln)), None)
        head = lines[:cut] if cut else lines[: self.settings["intro_lines"]]
        return [ln for ln in head if not self.skip_rx.search(ln)]

    def score(self, view, job):
        pts = self.settings["points"]
        hit = next((x for x in view["industries"] if self.rx.search(x)), None)
        if hit:
            return pts, [f"+{pts} industry ({hit})"]
        if not view["industries"] and self.settings["from_description"] and view.get("description"):
            for line in self.intro(view["description"]):
                for m in self.rx.finditer(line):
                    w = re.search(
                        r"[\w&'-]*" + re.escape(m.group(0)) + r"[\w&'-]*", line[max(0, m.start() - 30) :], re.I
                    )
                    word = w.group(0) if w else m.group(0)
                    near = line[max(0, m.start() - 25) : m.end() + 25]
                    if self.ignore_rx.search(word) or (self.weak_rx.search(word) and not self.cue_rx.search(near)):
                        continue
                    return pts, [f"+{pts} industry (from the company intro: “{word}”)"]
        return 0, []


class Remote(Scorer):
    settings_help = {
        "fully_remote_points": "Points added to a fully remote job.",
        "other_remote_points": "Points added to a remote-or-hybrid job that is not fully remote.",
    }
    name = "remote"
    description = "Points for fully remote (fewer for remote-or-hybrid)"
    settings_schema = {
        "fully_remote_points": {"type": "int", "min": 0, "max": 50, "label": "Points for fully remote"},
        "other_remote_points": {"type": "int", "min": 0, "max": 50, "label": "Points for remote or hybrid"},
    }
    defaults = {"fully_remote_points": 10, "other_remote_points": 4}

    def score(self, view, job):
        s = self.settings
        if re.fullmatch(r"\s*remote\s*", view["workplace"] or "", re.I):
            return s["fully_remote_points"], [f"+{s['fully_remote_points']} fully remote"]
        if view["workplace"]:
            return s["other_remote_points"], [f"+{s['other_remote_points']} {view['workplace'].lower()}"]
        return 0, []


class Freshness(Scorer):
    settings_help = {
        "fresh_hours": "A job posted within this many hours counts as fresh.",
        "fresh_points": "Points added to a fresh posting, so new ones rank higher. 0 turns the bonus off.",
    }
    name = "freshness"
    description = "Points for jobs posted in the last few hours"
    settings_schema = {
        "fresh_hours": {"type": "int", "min": 0, "max": 168, "label": "Posted within (hours)"},
        "fresh_points": {"type": "int", "min": 0, "max": 50, "label": "Points for a fresh posting"},
    }
    defaults = {"fresh_hours": 6, "fresh_points": 5}

    def score(self, view, job):
        s = self.settings
        if view["age_minutes"] <= s["fresh_hours"] * 60:
            return s["fresh_points"], [f"+{s['fresh_points']} posted in the last {s['fresh_hours']}h"]
        return 0, []


class Warnings(Scorer):
    settings_help = {
        "penalty_per_warning": "Points taken off for each warning on a card.",
        "penalty_per_lacking_skill": "Points taken off for each technology in the job's top skills that you lack.",
    }
    name = "warnings"
    description = "Points off per warning and per top skill that's a stack you lack"
    settings_schema = {
        "penalty_per_warning": {"type": "int", "min": 0, "max": 50, "label": "Points off per warning"},
        "penalty_per_lacking_skill": {"type": "int", "min": 0, "max": 50, "label": "Points off per skill you lack"},
    }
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
    settings_help = {
        "penalty_no_required_section": "Points taken off a posting with no requirements section, since its stack cannot be judged well.",
    }
    name = "required_section"
    description = "Points off when the posting has no clear required section"
    settings_schema = {
        "penalty_no_required_section": {
            "type": "int",
            "min": 0,
            "max": 50,
            "label": "Points off with no required section",
        }
    }
    defaults = {"penalty_no_required_section": 3}

    def score(self, view, job):
        if not view["has_required_section"]:
            p = self.settings["penalty_no_required_section"]
            return -p, [f"−{p} no clear required section"]
        return 0, []


# "Frontend: React 19, React Router 7, Tailwind" -- a short label, a colon, then 3+ separators
TOOLS_LINE = re.compile(r"^\W*[\w&/ .-]{1,30}:\s*(?:[^,|]*[,|]){3}")


class BackendFocus(Scorer):
    settings_help = {
        "backend_only_penalty": "Points taken off a role that is backend with no sign of front-end work. Set 0 if backend-only roles suit you.",
        "mainly_backend_penalty": "Points taken off a role that leans backend but mentions some front-end work.",
        "min_frontend_mentions": "With fewer front-end mentions than this, a backend-leaning posting counts as backend only.",
        "mixed_frontend_mentions": "With at least this many front-end mentions, a posting counts as mixed and loses no points.",
        "min_backend_mentions": "A posting needs at least this many backend mentions before its text alone marks it mainly backend.",
        "backend_title": "A pattern for titles that say the role is backend.",
        "broad_title": "A pattern for titles that say the role is wider than backend (full stack, front end, product).",
        "backend_role_statement": "A pattern for a sentence saying the company is hiring a backend person.",
        "backend_terms": "A pattern whose matches are counted as backend mentions in the posting.",
        "frontend_terms": "A pattern whose matches are counted as front-end mentions in the posting.",
        "backend_lean_title": "A pattern for titles that lean backend, such as '(Backend)' after a broader title.",
        "backend_lean_posting": "A pattern for posting text that says the role is backend-focused.",
    }
    name = "backend_focus"
    description = "A few points off when the job is mainly or only backend engineering"
    settings_schema = {
        "backend_only_penalty": {"type": "int", "min": 0, "max": 100, "label": "Points off a backend-only role"},
        "mainly_backend_penalty": {"type": "int", "min": 0, "max": 100, "label": "Points off a mainly-backend role"},
        "min_frontend_mentions": {"type": "int", "min": 0, "advanced": True},
        "mixed_frontend_mentions": {"type": "int", "min": 0, "advanced": True},
        "min_backend_mentions": {"type": "int", "min": 0, "advanced": True},
    }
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


def phrase_rx(words):
    """Whole words in any case; a space or hyphen in one matches either, or neither ("full stack")."""
    alts = [r"[\s-]?".join(re.escape(x) for x in re.split(r"[\s-]+", w.strip()) if x) for w in words]
    alts = sorted((a for a in alts if a), key=len, reverse=True)
    return re.compile(r"(?<![\w.#+])(?:" + "|".join(alts) + r")(?![\w#+])", re.I) if alts else re.compile(r"(?!x)x")


class RoleFocus(Scorer):
    """Kinds of role you want more or less of, in your own words, for any field (#17)."""

    name = "role_focus"
    description = "Points for or against the kinds of role you name, in any field"
    settings_help = {
        "focuses": "One entry per kind of role: a name, the words that signal it, words showing a role is wider "
        "than that (offset, optional), and points: positive to favor it, negative to avoid it.",
        "min_mentions": "Without one of the words in the title, a posting needs at least this many mentions of them, "
        "and more of them than of the offset words.",
    }
    settings_schema = {
        "focuses": {"type": "list", "advanced": True, "label": "Kinds of role to favor or avoid"},
        "min_mentions": {"type": "int", "min": 1, "max": 50, "advanced": True},
    }
    defaults: dict[str, Any] = {"focuses": [], "min_mentions": 3}

    def setup(self):
        self.focuses = []
        for entry in self.settings["focuses"]:
            entry = entry if isinstance(entry, dict) else {}
            name, words, points = entry.get("name"), entry.get("words"), entry.get("points")
            offset = entry.get("offset", [])
            lists = all(isinstance(x, list) and all(isinstance(w, str) for w in x) for x in (words, offset))
            if not (isinstance(name, str) and name and lists and words and type(points) is int and -50 <= points <= 50):
                raise PluginError(
                    "[plugins.role_focus] each entry needs a name, a list of words, points from -50 to 50, "
                    "and optionally a list of offset words"
                )
            self.focuses.append((name, phrase_rx(words), phrase_rx(offset), points))

    def signal(self, view, words, offset):
        """Why the job is of this kind, or "" when it isn't."""
        title = view.get("title") or ""
        if offset.search(title):
            return ""
        if said := words.search(title):
            return f"title says “{said.group(0)}”"
        text = view.get("description") or ""
        mine, other = len(words.findall(text)), len(offset.findall(text))
        if mine >= self.settings["min_mentions"] and mine > other:
            return f"posting mentions it {mine} times"
        return ""

    def score(self, view, job):
        total, why = 0, []
        for name, words, offset, points in self.focuses:
            if points and (said := self.signal(view, words, offset)):
                total += points
                why.append(f"{'+' if points > 0 else '−'}{abs(points)} {name} focus ({said})")
        return total, why
