"""Plain-text resume and cover letter -> rtk_core.api.Resume / Letter."""

import re

from rtk_core.api import Letter, Resume, Role

SECTIONS = ("SUMMARY", "EXPERIENCE", "SKILLS", "EDUCATION")


def is_date(line):
    return bool(re.fullmatch(r"[A-Z]+ \d{4}\s*-\s*(?:[A-Z]+ \d{4}|CURRENT|PRESENT)", line))


def is_cover_letter(path, text):
    """Cover letters: 'Cover' in the filename, or a first line with no '| title'."""
    return "cover" in path.name.lower() or "|" not in text.splitlines()[0]


def parse_resume(text):
    lines = [ln.rstrip() for ln in text.splitlines()]
    name_line, contact = lines[0], lines[1]
    name, _, role = (x.strip() for x in name_line.partition("|"))
    body: dict[str, list[str]] = {s: [] for s in SECTIONS}
    cur = None
    for ln in lines[2:]:
        if ln.strip() in SECTIONS:
            cur = ln.strip()
        elif cur and ln.strip():
            body[cur].append(ln.strip())
    roles: list[Role] = []
    for ln in body["EXPERIENCE"]:
        if ln.startswith("➢"):
            if roles:
                roles[-1].bullets.append(ln[1:].strip())
        elif is_date(ln) and roles:
            roles[-1].dates = ln
        else:
            roles.append(Role(ln))
    return Resume(
        name=name,
        role=role,
        contact=contact,
        summary=body["SUMMARY"],
        roles=roles,
        skills=body["SKILLS"],
        education=body["EDUCATION"],
        sections=body,
    )


def parse_letter(text):
    blocks = [[ln.strip() for ln in b.splitlines() if ln.strip()] for b in re.split(r"\n\s*\n", text.strip())]
    return Letter(blocks=[b for b in blocks if b], text=text)
