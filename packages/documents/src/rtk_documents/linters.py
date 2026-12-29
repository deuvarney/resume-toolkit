"""The resume checker: CLAUDE.md's resume rules as code. Budgets come from the
format plugin's settings ([plugins.classic]); word lists from [plugins.wording]."""

import re

from rtk_core.api import Issue, Linter

DEFAULT_BUDGETS = {
    "bullets_per_role": [5, 4, 2],
    "bullet_chars": [220, 200, 170],
    "one_line_chars": 115,
    "three_line_chars": 330,
    "summary_chars": 550,
    "skills_lines": 6,
    "skill_line_chars": 113,
    "total_chars": 3650,
}


def budgets(fmt):
    return {**DEFAULT_BUDGETS, **(fmt.settings if fmt else {})}


def per_role(values, i):
    """The limit for position i; positions past the list use its last number."""
    return values[min(i, len(values) - 1)]


def over(n, limit):
    return bool(limit) and n > limit  # 0: no limit


def role_name(r):
    return r.head.split("|")[0].strip()


class Structure(Linter):
    name = "structure"
    description = "Fixed structure: sections, bullets per role, skills lines, ALL CAPS dates"

    def lint(self, resume, fmt):
        b, out = budgets(fmt), []
        for s in b.get("sections", ("SUMMARY", "EXPERIENCE", "SKILLS", "EDUCATION")):
            if not resume.sections.get(s):
                out.append(Issue("error", self.name, s, "section missing or empty"))
        want = b["bullets_per_role"]
        got = [len(r.bullets) for r in resume.roles]
        if b.get("exact_bullets", True):
            if got != want:
                out.append(
                    Issue("error", self.name, "EXPERIENCE", f"bullets per role are {got}, the format wants {want}")
                )
        elif any(n > per_role(want, i) for i, n in enumerate(got)):
            out.append(Issue("error", self.name, "EXPERIENCE", f"bullets per role are {got}, at most {want}"))
        if over(len(resume.roles), b.get("positions_max", 0)):
            out.append(
                Issue("error", self.name, "EXPERIENCE", f"{len(resume.roles)} positions, at most {b['positions_max']}")
            )
        if b.get("require_dates_caps", True):
            for r in resume.roles:
                if not r.dates:
                    out.append(
                        Issue(
                            "error", self.name, role_name(r), "no date line in ALL CAPS (e.g. JANUARY 2020 - CURRENT)"
                        )
                    )
        have, lines = len(resume.skills), b["skills_lines"]
        if (have != lines) if b.get("exact_skills_lines", True) else (have > lines):
            out.append(Issue("error", self.name, "SKILLS", f"{have} skills lines, the format wants {lines}"))
        most = b.get("skills_per_line_max", 0)
        for i, s in enumerate(resume.skills, 1):
            if over(s.count("|") + 1, most):
                out.append(Issue("error", self.name, f"SKILLS line {i}", f"{s.count('|') + 1} skills, at most {most}"))
        for i, s in enumerate(resume.skills, 1):
            if not s.startswith("➢") or s.count(":") != 1:
                out.append(
                    Issue("error", self.name, f"SKILLS line {i}", "should read '➢ Category: item | item' (one colon)")
                )
        return out


class Length(Linter):
    name = "length"
    description = "Character budgets per section, bullet and the whole page"

    def lint(self, resume, fmt):
        b, out = budgets(fmt), []
        summary = len(" ".join(resume.summary))
        if over(summary, b["summary_chars"]):
            out.append(Issue("error", self.name, "SUMMARY", f"{summary} chars, budget {b['summary_chars']}"))
        for at, r in enumerate(resume.roles):
            limit = per_role(b["bullet_chars"], at)
            lens = [len("➢ " + x) for x in r.bullets]
            one_liner = any(n <= b["one_line_chars"] for n in lens)
            for i, n in enumerate(lens, 1):
                # one bullet may run to 3 lines only if another in the role fits on 1
                if over(n, limit) and not (
                    one_liner and n <= b["three_line_chars"] and sum(1 for m in lens if m > limit) == 1
                ):
                    out.append(
                        Issue(
                            "error",
                            self.name,
                            f"{role_name(r)} bullet {i}",
                            f"{n} chars, budget {limit}"
                            + (" (one bullet may run to 3 lines only if another fits on 1)" if not one_liner else ""),
                        )
                    )
        for i, s in enumerate(resume.skills, 1):
            if over(len(s), b["skill_line_chars"]):
                out.append(
                    Issue("error", self.name, f"SKILLS line {i}", f"{len(s)} chars, budget {b['skill_line_chars']}")
                )
        total = total_chars(resume)
        if over(total, b["total_chars"]):
            out.append(Issue("error", self.name, "whole resume", f"{total} chars, budget {b['total_chars']}"))
        return out


def total_chars(resume):
    parts = [resume.name, resume.role, resume.contact, *resume.summary, *resume.skills, *resume.education]
    for r in resume.roles:
        parts += [r.head, r.dates] + ["➢ " + x for x in r.bullets]
    return sum(len(p) for p in parts)


def lengths(resume, fmt):
    """[(where, chars, limit)] for the render report (CLAUDE.md: report every section)."""
    b = budgets(fmt)
    rows = [("SUMMARY", len(" ".join(resume.summary)), b["summary_chars"])]
    for at, r in enumerate(resume.roles):
        limit = per_role(b["bullet_chars"], at)
        rows += [(f"{role_name(r)} bullet {i}", len("➢ " + x), limit) for i, x in enumerate(r.bullets, 1)]
    rows += [(f"SKILLS line {i}", len(s), b["skill_line_chars"]) for i, s in enumerate(resume.skills, 1)]
    rows.append(("whole resume", total_chars(resume), b["total_chars"]))
    return rows


class Wording(Linter):
    settings_help = {
        "banned": "Filler words the resume checker rejects in the summary and bullets. Add words you want kept out; remove any you want to allow.",
        "shared_credit": "Phrases that share the credit for work ('helped with'). The checker rejects them so every bullet states what you did.",
    }
    name = "wording"
    description = "Filler intensifiers and shared-credit phrases"
    defaults = {
        "banned": [
            "significantly",
            "sophisticated",
            "rigorously",
            "seamlessly",
            "elegant",
            "comprehensive",
            "mission-critical",
            "cutting-edge",
            "robust",
            "diverse",
            "numerous",
            "essential",
        ],
        "shared_credit": ["co-designed", "co-wrote", "helped with", "contributed to"],
    }

    def lint(self, resume, fmt):
        out = []
        first = self.settings.get("no_first_person") or budgets(fmt).get("no_first_person")
        texts = [("SUMMARY", " ".join(resume.summary))]
        for r in resume.roles:
            texts += [(f"{role_name(r)} bullet {i}", x) for i, x in enumerate(r.bullets, 1)]
        for where, text in texts:
            if first and re.search(r"\b(I|me|my|My)\b", text):
                out.append(Issue("error", self.name, where, "first person (I, me, my)"))
            for word in self.settings["banned"]:
                if re.search(rf"(?i)\b{re.escape(word)}\b", text):
                    out.append(Issue("error", self.name, where, f"filler word: {word!r} (say what changed instead)"))
            for phrase in self.settings["shared_credit"]:
                if re.search(rf"(?i)\b{re.escape(phrase)}\b", text):
                    out.append(
                        Issue("error", self.name, where, f"shared-credit wording: {phrase!r} (sole ownership only)")
                    )
        return out


class OpeningVerbs(Linter):
    name = "opening_verbs"
    description = "Every bullet in a role starts with a different verb"

    def lint(self, resume, fmt):
        out: list[Issue] = []
        if not budgets(fmt).get("vary_opening_verbs", True):
            return out
        for r in resume.roles:
            seen: dict[str, int] = {}
            for i, x in enumerate(r.bullets, 1):
                verb = (re.findall(r"[A-Za-z-]+", x) or [""])[0].lower()
                if verb in seen:
                    out.append(
                        Issue(
                            "error",
                            self.name,
                            f"{role_name(r)} bullet {i}",
                            f"opens with {verb!r}, like bullet {seen[verb]}",
                        )
                    )
                seen.setdefault(verb, i)
        return out


class Tails(Linter):
    name = "tails"
    description = "Bullets that spill 1-3 words onto their last line (estimate: ~115 chars per line)"

    def lint(self, resume, fmt):
        width, out = budgets(fmt)["one_line_chars"], []
        for r in resume.roles:
            for i, x in enumerate(r.bullets, 1):
                words, line, last = ("➢ " + x).split(), "", []
                for w in words:
                    if line and len(line) + 1 + len(w) > width:
                        line, last = w, [w]
                    else:
                        line = f"{line} {w}".strip()
                        last.append(w)
                if len("➢ " + x) > width and len(last) <= 3:
                    out.append(
                        Issue(
                            "warn",
                            self.name,
                            f"{role_name(r)} bullet {i}",
                            f"last line is just {' '.join(last)!r}: trim to end a line earlier",
                        )
                    )
        return out
