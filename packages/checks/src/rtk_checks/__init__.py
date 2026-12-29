"""Job checks: title filter, US location, required stack, labor-certification ads.

Settings live in [plugins.title], [plugins.us_location] and [plugins.stack] of
user/toolkit.toml; examples/user/toolkit.toml explains each one.
"""

import re

from rtk_core.api import DROP, NON_US, Check
from rtk_core.plugins import PluginError
from rtk_core.util import short


def words_rx(words):
    """Whole-word, case-insensitive match of any of `words`; "-" and spaces are
    interchangeable ("full stack" matches "Full-Stack")."""
    alts = "|".join(re.escape(w).replace(r"\ ", r"[\s-]+") for w in words)
    return re.compile(r"(?<![\w-])(?:" + alts + r")(?![\w-])", re.I)


def _need(settings, plugin, *keys):
    missing = [k for k in keys if k not in settings]
    if missing:
        raise PluginError(f"[plugins.{plugin}] needs {', '.join(missing)} (see examples/user/toolkit.toml)")


class Title(Check):
    settings_help = {
        "area_words": "A job title must contain one of these (for example Software) to be considered at all. Add words to widen the search, remove them to narrow it.",
        "role_words": "The title must also contain one of these (for example Engineer). Both lists have to match before the job page is opened.",
        "exclude_words": "A title containing any of these words is skipped before its page is opened. Example: Manager, Intern.",
        "exclude_patterns": "Like the excluded words, but as patterns, for cases a single word cannot express. A matching title is skipped.",
    }
    name = "title"
    description = "Keeps jobs whose title has an area word and a role word and no excluded word"
    # no defaults (each user sets them); listed so `toolkit check` knows them
    extra_settings = ("area_words", "role_words", "exclude_words", "exclude_patterns")
    settings_schema = {
        "area_words": {"type": "list[str]", "label": "Title area words", "help": "A title needs one (e.g. Software)"},
        "role_words": {"type": "list[str]", "label": "Title role words", "help": "And one of these (e.g. Engineer)"},
        "exclude_words": {
            "type": "list[str]",
            "label": "Titles you don't want",
            "help": "A title with any of these words is skipped",
        },
        "exclude_patterns": {"type": "list[regex]", "advanced": True, "label": "Title patterns you don't want"},
    }

    def setup(self):
        s = self.settings
        _need(s, "title", "area_words", "role_words", "exclude_words")
        self.area, self.role = words_rx(s["area_words"]), words_rx(s["role_words"])
        self.exclude = [words_rx(s["exclude_words"])] + [re.compile(x) for x in s.get("exclude_patterns", [])]

    def ok(self, title):
        return bool(
            self.area.search(title) and self.role.search(title) and not any(rx.search(title) for rx in self.exclude)
        )

    def prefilter(self, job):
        return None if self.ok(job["title"]) else DROP


class USLocation(Check):
    settings_help = {
        "us_patterns": "Patterns that mean a listed location is in the United States. The check reads each job's location with them; unmatched jobs go to the outside-the-US list.",
        "require": "'any': one US location is enough. 'all': every listed location must be in the US.",
    }
    name = "us_location"
    description = "Sends jobs outside the US to their own section (listed, not checked)"
    defaults = {
        "us_patterns": [r"\b(USA|US|United States)\b", r"\bU\.S\.(A\.?)?", r"(?i)\d+ Locations"],
        # a job with several places (`locations` from the source): US if "any" place is in
        # the US, or only if "all" of them are
        "require": "any",
    }

    def setup(self):
        self.patterns = [re.compile(x) for x in self.settings["us_patterns"]]
        # for a single place, a "N Locations" count pattern means nothing
        self.place_patterns = [rx for rx in self.patterns if not rx.search("3 Locations")]
        if self.settings["require"] not in ("any", "all"):
            raise PluginError('[plugins.us_location] require: use "any" or "all"')

    def place_is_us(self, place):
        if isinstance(place, dict):
            if place.get("us") is not None:  # the source read the place
                return bool(place["us"])
            place = place.get("name", "")
        return any(rx.search(place or "") for rx in self.place_patterns)

    def is_us(self, job):
        locs = job.get("locations") or []
        if locs:  # the places themselves (#19); a count like "8 Locations" decides nothing
            us = [self.place_is_us(p) for p in locs]
            return any(us) if self.settings["require"] == "any" else all(us)
        if job.get("is_us") is not None:  # a source that knows (job boards) says so
            return bool(job["is_us"])
        loc = job.get("location", "")
        return not loc or any(rx.search(loc) for rx in self.patterns)

    def prefilter(self, job):
        return None if self.is_us(job) else NON_US


class Stack(Check):
    settings_help = {
        "dealbreakers": "Technologies you lack, as name = pattern. A job whose required section needs one is rejected. Remove a row once you have the skill; add one for a stack you will not be hired for.",
        "less_preferred": "Stacks you can do but would rather not, as name = pattern. Jobs built around them move to the 'Less preferred' list below the main matches.",
        "flags": "Words worth knowing about, as name = pattern. A match adds a chip to the card and changes neither the score nor the list.",
        "my_languages": "A pattern naming the languages you know. 'Java or Python' is not held against you when one of the choices matches it.",
        "optional_markers": "A pattern for wording that makes a requirement optional ('nice to have', 'a plus'). Matches near a dealbreaker keep it from rejecting the job.",
        "required_markers": "A pattern for wording that makes a requirement firm ('required', 'must have'). It outweighs the optional wording around a dealbreaker.",
        "reject_on_title": "Dealbreaker names that reject a job when they appear in its title, before the posting is read. Use it for stacks that define the whole role.",
        "headings": "Patterns that recognize a posting's section headings: 'required' marks the requirements section, 'other' marks sections that are not requirements.",
    }
    name = "stack"
    description = "Rejects jobs whose required section needs a stack you lack; warns, flags, marks less preferred"
    extra_settings = (
        "my_languages",
        "optional_markers",
        "required_markers",
        "dealbreakers",
        "headings",
        "reject_on_title",
        "flags",
        "less_preferred",
    )
    settings_schema = {
        "dealbreakers": {
            "type": "table[regex]",
            "label": "Dealbreakers",
            "help": "Stacks you lack: a required section that needs one rejects the job",
        },
        "less_preferred": {
            "type": "table[regex]",
            "label": "Less preferred",
            "help": "Jobs built around these are listed below the main matches",
        },
        "flags": {"type": "table[regex]", "advanced": True, "label": "Flags shown on the card"},
        "my_languages": {"type": "regex", "advanced": True, "label": "Your languages (pattern)"},
        "optional_markers": {"type": "regex", "advanced": True},
        "required_markers": {"type": "regex", "advanced": True},
        "reject_on_title": {"type": "list[str]", "advanced": True, "label": "Dealbreakers that reject from the title"},
        "headings": {"type": "table", "advanced": True},
    }

    def setup(self):
        s = self.settings
        _need(s, "stack", "my_languages", "optional_markers", "required_markers", "dealbreakers", "headings")
        self.my_languages = re.compile(s["my_languages"])
        self.dealbreakers = {k: re.compile(v) for k, v in s["dealbreakers"].items()}
        self.optional = re.compile(s["optional_markers"])
        self.required = re.compile(s["required_markers"])
        self.title_names = s.get("reject_on_title", [])
        unknown = [n for n in self.title_names if n not in self.dealbreakers]
        if unknown:
            raise PluginError(f"[plugins.stack] reject_on_title names {unknown}, which aren't in dealbreakers")
        self.flags = {k: re.compile(v) for k, v in s.get("flags", {}).items()}
        self.less = {k: re.compile(v) for k, v in s.get("less_preferred", {}).items()}
        self.head_required = re.compile(s["headings"]["required"])
        self.head_other = re.compile(s["headings"]["other"])

    # ---------------------------------------------------------------- title
    def title_dealbreakers(self, title):
        """Dealbreaker stacks named in the title, unless the title also names one
        of your languages (then the description decides)."""
        hits = [n for n in self.title_names if self.dealbreakers[n].search(title)]
        return [] if self.my_languages.search(title) else hits

    def prefilter(self, job):
        hits = self.title_dealbreakers(job["title"])
        return ("reject", hits, f"In the title: {job['title']}") if hits else None

    # ---------------------------------------------------------- description
    def required_lines(self, lines):
        """Lines under 'required' headings. None if no such heading exists."""
        found, mode, out = False, "other", []
        for line in lines:
            heading = line.startswith("## ") or (len(line) < 70 and line.endswith(":") and not line.startswith("•"))
            if heading:
                h = line.lstrip("# ").strip()
                if self.head_other.search(h) and not re.search(r"^(required|minimum|basic)", h, re.I):
                    mode = "other"
                elif self.head_required.search(h):
                    mode, found = "req", True
                continue
            if mode == "req":
                out.append(line)
        return out if found else None

    def check_lines(self, lines):
        req = self.required_lines(lines)
        scope = req if req is not None else lines
        blockers, soft, flags, less = [], [], set(), []
        for line in scope:
            lp = [n for n, rx in self.less.items() if rx.search(line)]
            if lp and req is not None and not (self.optional.search(line) and not self.required.search(line)):
                less.append((lp, line.lstrip("• ")))
            hits = [name for name, rx in self.dealbreakers.items() if rx.search(line)]
            if hits:
                clean = line.lstrip("• ")
                if req is None:
                    soft.append((hits, clean, "mentioned, but no clear required section"))
                elif self.optional.search(line) and not self.required.search(line):
                    soft.append((hits, clean, "marked optional on a required list"))
                elif self.my_languages.search(line):
                    soft.append((hits, clean, "named alongside a language you have"))
                else:
                    blockers.append((hits, clean))
            for name, rx in self.flags.items():
                if name in ("GCP", "Azure") and re.search(r"\bAWS\b|Amazon Web Services", line):
                    continue  # "AWS, Azure, or GCP" is satisfied by AWS
                if rx.search(line):
                    flags.add(name)
        return {
            "has_required_section": req is not None,
            "blockers": blockers,
            "soft": soft,
            "flags": sorted(flags),
            "less_preferred": less,
        }

    def check(self, job, lines):
        r, c = self.check_lines(lines), job["check"]
        c["has_required_section"] = r["has_required_section"]
        c["blockers"] += r["blockers"]
        c["soft"] += r["soft"]
        c["flags"] = sorted(set(c["flags"]) | set(r["flags"]))
        c["less_preferred"] += r["less_preferred"]

    def less_preferred_reasons(self, title, check):
        """Why a match belongs in the 'Less preferred' section, or [] if it doesn't."""
        reasons = [f"{n} in the title" for n, rx in self.less.items() if rx.search(title)]
        for hits, line in check.get("less_preferred", []):
            reasons += [
                f"{n} required: “{short(line, 110)}”" for n in hits if not any(r.startswith(n) for r in reasons)
            ]
        return reasons

    def after_checks(self, job):
        if not job["check"]["blockers"]:
            job["less_preferred"] = self.less_preferred_reasons(job["title"], job["check"])

    def annotate(self, view, job):
        view["lacking_skills"] = [x for x in view["skills"] if any(rx.search(x) for rx in self.dealbreakers.values())]
        view["lacking_stacks"] = [n for n, rx in self.dealbreakers.items() if rx.search(job.get("top_skills") or "")]


class LaborCert(Check):
    """Postings that read like a US labor-certification (PERM) ad: the notice an
    employer publishes while sponsoring a specific person for a green card. They're
    real openings, but often written around the person already in the role, so the
    odds for anyone else are lower. Never rejects a job: it labels the card."""

    settings_help = {
        "signals": "[name, weight, pattern] rows. Each pattern that matches a posting adds its weight; the total decides whether it looks like a labor-certification notice. Add a row for a phrase you keep seeing in them.",
        "possible_at": "A posting whose matched weights reach this total is marked as a possible labor-certification notice. Lower it to flag more postings.",
        "likely_at": "A total at or above this marks the posting as a likely labor-certification notice. Keep it above the 'possible' number.",
    }

    name = "labor_cert"
    description = "Labels postings that read like a green-card labor-certification (PERM) ad"
    defaults = {
        # [what it looks like, weight, regex]: weights add up across the posting
        "signals": [
            [
                "company and work site in the first line",
                2,
                r"\((?:[^()\n]*?\b(?:Inc|LLC|L\.L\.C|Corp|Corporation|Ltd|LLP)\b\.?)[^()\n]*;\s*[^()\n]+\)",
            ],
            [
                "experience 'in the job offered' or 'related occupation'",
                2,
                r"(?i)\bin the (?:position|job|occupation) offered\b|\bor (?:a |any )?related (?:occupation|role)\b",
            ],
            ["'in the alternative, the employer will accept'", 2, r"(?i)\bin the alternative\b[^.\n]{0,80}\baccept"],
            ["'... permitted pursuant to company policy'", 2, r"(?i)\bpermitted pursuant to company policy\b"],
            [
                "names the labor certification",
                3,
                r"(?i)\bPERM\b|\blabor certification\b|\bnotice of filing\b|\bETA[- ]?9089\b",
            ],
            ["'multiple positions'", 1.5, r"(?i)\bmultiple (?:positions|openings)\b"],
            ["#LI-DNI (kept off LinkedIn)", 1, r"#LI-DNI\b"],
            ["degree 'or foreign equivalent'", 1, r"(?i)\bforeign (?:educational )?equivalent\b"],
            ["'any interested applicant may ...'", 1, r"(?i)\bany interested applicant\b"],
            [
                "years spelled out, 'five (5) years'",
                0.5,
                r"(?i)\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s*\(\d+\)\s*(?:years?|months?)\b",
            ],
            ["salary quoted to the cent", 0.5, r"\$\s?\d{1,3}(?:,\d{3})+\.\d{2}\b"],
        ],
        "possible_at": 3.5,  # total weight for "possible"
        "likely_at": 5,  # total weight for "likely"
    }

    def setup(self):
        try:
            self.signals = [(str(n), float(w), re.compile(rx)) for n, w, rx in self.settings["signals"]]
        except (ValueError, TypeError, re.error) as e:
            raise PluginError(f"[plugins.labor_cert] signals: use [name, weight, regex] entries ({e})") from None

    def assess(self, title, text):
        """{"level": "likely" | "possible", "score", "signals"} or None."""
        hay = f"{title or ''}\n{text or ''}"
        hits = [(n, w) for n, w, rx in self.signals if rx.search(hay)]
        score = sum(w for _, w in hits)
        s = self.settings
        if score >= s["likely_at"]:
            level = "likely"
        elif score >= s["possible_at"]:
            level = "possible"
        else:
            return None
        return {"level": level, "score": score, "signals": [n for n, _ in hits]}

    def check(self, job, lines):
        job["labor_cert"] = self.assess(job.get("title"), "\n".join(lines))

    def annotate(self, view, job):
        # the saved posting when there is one (older days too), else what check() found
        found = self.assess(view.get("title"), view["description"]) if view.get("description") else None
        view["labor_cert"] = found or job.get("labor_cert")
