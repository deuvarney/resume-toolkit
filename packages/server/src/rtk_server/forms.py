"""An application form already read with `ats fetch`, as Prepare shows it: each question with what your answer
bank says, or what is left for you, and how the form's posting compares with the job's card. Nothing here asks a
website or submits anything. It writes only what you give it: an answer to the bank, a job's links beside its form."""

import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any

from rtk_apply.cli import categorize, norm, title_key
from rtk_core.paths import Paths
from rtk_core.util import salary_range

from .documents import company_key

# topics with one meaning, where an answer saved under other wording is still worth offering (to be checked)
BY_TOPIC = {"Work authorization", "Sponsorship", "Pay expectations", "Why this company", "How did you hear"}
META = re.compile(r"^(Status|Used|Seen as|Length|Note|Source):", re.I)
YOURS = re.compile(r"(?i)fills? this in by hand|you answer")
# a line that would be read as a heading or a field of the bank, not as part of an answer
RESERVED = re.compile(r"(?im)^\s*(## |\*\*Rules\*\*|(Status|Used|Seen as|Length|Note|Source|Answer|Rule):)")
DOLLARS = re.compile(r"\$\s?(?:\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])")
ANYWHERE = {"remote", "united", "states", "us", "usa", "u", "s", "the", "of", "or", "and", "in"}
MAX_ANSWER = 4000


class Refused(ValueError):
    pass


def plain(label: str) -> str:
    """Seen as: "..." can't hold a double quote."""
    return norm(label.replace('"', "'"))


def entries(path: Path) -> list[dict[str, Any]]:
    """The "## label" entries of one answer bank file."""
    try:
        text = path.read_text()
    except (OSError, UnicodeError):
        return []
    out = []
    for chunk in re.split(r"(?m)^## ", text)[1:]:
        label, _, body = chunk.partition("\n")
        status = re.search(r"(?m)^Status:\s*(\w+)", body)
        seen = re.search(r"(?m)^Seen as:(.*)$", body)
        direct = re.search(r"(?m)^Answer:\s*(.+)$", body)
        rule = re.search(r"(?m)^Rule:\s*(.+)$", body)
        if direct:
            answer = direct.group(1)
        elif rule:
            answer = "Your rule: " + rule.group(1)
        else:
            prose = body.split("**Rules**")[0].splitlines()
            answer = "\n".join(line for line in prose if not META.match(line))
        out.append(
            {
                "label": label.strip(),
                "status": status.group(1).lower() if status else "",
                "seen": re.findall(r'"([^"]+)"', seen.group(1)) if seen else [],
                "answer": answer.strip(),
                "rule": bool(rule and not direct),
            }
        )
    return out


def answer(question: dict[str, Any], bank: Path) -> dict[str, Any]:
    """{state, answer, from}: "ready" the same wording as a saved answer; "check" matched by topic, a draft,
    a rule or a template; "you" yours to answer; "missing" nothing saved."""
    label = str(question.get("label") or "")
    topic, name = bank_file(question)
    out = {"topic": topic, "state": "missing", "answer": "", "from": "", "note": ""}
    if name is None:  # demographic, consent, follow-ups: never filled
        return {**out, "state": "you"}
    saved = entries(bank / name)
    exact = next((e for e in saved if plain(label) in {plain(s) for s in e["seen"]}), None)
    found = exact
    if not found and topic in BY_TOPIC:
        found = next((e for e in saved if any(categorize(s)[0] == topic for s in e["seen"])), None)
    if not found and "linkedin" in label.lower():
        found = next((e for e in saved if "linkedin" in e["label"].lower()), None)
    if not found or not found["answer"]:
        return out
    if YOURS.search(found["answer"]):
        return {**out, "state": "you"}
    ready = exact and found["status"] in ("approved", "used") and not found["rule"] and "<" not in found["answer"]
    note = ""
    choices = {str(o).strip().lower() for o in question.get("options") or []}
    if choices:  # each company words its choices its own way
        given = [found["answer"]] if found["answer"].strip().lower() in choices else found["answer"].split(";")
        if not all(g.strip().lower() in choices for g in given):
            ready, note = False, "Your saved answer isn't one of this form's choices."
    return {
        **out,
        "state": "ready" if ready else "check",
        "answer": found["answer"],
        "from": f"{name}: {found['label']}",
        "note": note,
    }


def bank_file(question: dict[str, Any]) -> tuple[str, str | None]:
    """(topic, the bank file that holds its answer); no file for the questions only you answer."""
    topic, name = categorize(str(question.get("label") or ""), str(question.get("section") or "application"))
    harmless = topic.startswith(("Uncategorized", "Icebreaker", "Languages spoken"))
    return topic, "open-questions.md" if name is None and harmless else name


def _forms(paths: Paths) -> list[tuple[Path, dict[str, Any]]]:
    out = []
    base = paths.jobs / "applications"
    for f in base.glob("*/form.json") if base.is_dir() else []:
        try:
            out.append((f, json.loads(f.read_text())))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda x: -x[0].stat().st_mtime)


def score(card: dict[str, str], form: dict[str, Any]) -> int:
    return sum({"same": 1, "differs": -1}.get(row["verdict"], 0) for row in compare(card, form))


def locate(
    paths: Paths, url: str, company: str, title: str, card: dict[str, str] | None = None
) -> tuple[Path, dict[str, Any]] | None:
    """The form already read for this job: by its link, or else the best fit among those of this company
    with this title, or one title containing the other."""
    forms = _forms(paths)
    for f, form in forms:
        posting = str(form.get("id") or "")
        if url and (url == form.get("url") or (len(posting) > 5 and posting in url)):
            return f, form
    want, fits = title_key(title), []
    for f, form in forms:
        have = title_key(str(form.get("title") or ""))
        if company and want and have and company_key(str(form.get("board") or "")) == company_key(company):
            exact = have == want
            points = score(card or {}, form)
            # another title is only offered when something else about it agrees
            if exact or ((want in have or have in want) and points > 0):
                fits.append(((exact, points), (f, form)))
    return max(fits, key=lambda x: x[0])[1] if fits else None


def find(paths: Paths, url: str, company: str, title: str, card: dict[str, str] | None = None) -> dict[str, Any]:
    got = locate(paths, url, company, title, card)
    return describe(paths, *got, {**(card or {}), "title": title}) if got else {"found": False}


def places(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower())) - ANYWHERE


def board_salary(lines: list[str]) -> tuple[int, int]:
    """The annual range the posting's own text gives, or (0, 0)."""
    for line in lines:
        figures = DOLLARS.findall(str(line))
        if figures:
            low, high = salary_range(" ".join(figures))
            if low >= 30_000:  # not a stipend, a budget or a referral bonus
                return low, high
    return 0, 0


def money(low: int, high: int) -> str:
    return f"${low // 1000}K" if low == high else f"${low // 1000}K to ${high // 1000}K"


def day(text: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def compare(card: dict[str, str], form: dict[str, Any]) -> list[dict[str, str]]:
    """Location, posting date and salary, the job's card beside the board: same, differs or unknown."""

    def row(name: str, mine: str, theirs: str, same: bool) -> dict[str, str]:
        verdict = "unknown" if not (mine and theirs) else "same" if same else "differs"
        return {"name": name, "card": mine, "board": theirs, "verdict": verdict}

    here = card.get("location", "")
    listed = [str(x) for x in [form.get("location"), *(form.get("locations") or [])] if x]
    there = listed[0] if listed else ""
    board_words = set().union(*(places(x) for x in listed)) if listed else set()
    both_remote = "remote" in here.lower() and any("remote" in x.lower() for x in listed)
    nationwide = not places(here) and any(not places(x) for x in listed)
    out = [row("Location", here, there, bool(places(here) & board_words) or both_remote or nationwide)]

    mine, theirs = day(card.get("posted", "")), day(str(form.get("updated") or ""))
    close = mine is not None and theirs is not None and abs((mine - theirs).days) <= 14
    out.append(row("Posted", str(mine or ""), str(theirs or ""), close))

    try:
        low, high = int(float(card.get("salary_low") or 0)), int(float(card.get("salary_high") or 0))
    except ValueError:
        low, high = 0, 0
    got = board_salary(form.get("lines") or [])
    overlap = bool(high and got[1]) and low <= got[1] and got[0] <= high
    out.append(row("Salary", money(low, high) if high else "", money(*got) if got[1] else "", overlap))
    mine_title, board_title = card.get("title", ""), str(form.get("title") or "")
    if mine_title and board_title and title_key(mine_title) != title_key(board_title):
        out.insert(0, row("Title", mine_title, board_title, False))
    return out


def web(url: str) -> bool:
    return bool(re.fullmatch(r"https?://[^\s\"<>]+", url))


def saved_links(file: Path) -> list[dict[str, str]]:
    try:
        got = json.loads(file.with_name("links.json").read_text())
        return [x for x in got if web(str(x["url"]))]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def card_of(asked: dict[str, Any]) -> dict[str, str]:
    return {k: str(asked.get(k) or "") for k in ("location", "posted", "salary_low", "salary_high")}


def asked_form(paths: Paths, asked: dict[str, Any]) -> tuple[Path, dict[str, Any]] | None:
    url, company, title = (str(asked.get(k) or "") for k in ("url", "company", "title"))
    return locate(paths, url, company, title, card_of(asked))


def keep_links(paths: Paths, asked: dict[str, Any]) -> dict[str, Any]:
    """Save where this job is listed (your job sources, the company's site) beside its form."""
    got = asked_form(paths, asked)
    if not got:
        raise Refused("no form has been read for this job")
    links = {x["url"]: x for x in saved_links(got[0])}
    for x in asked.get("links") or []:
        url = str(x.get("url") or "") if isinstance(x, dict) else ""
        if web(url) and len(url) < 600:
            links.setdefault(url, {"label": str(x.get("label") or "Listing")[:60], "url": url})
    kept = list(links.values())[:12]
    got[0].with_name("links.json").write_text(json.dumps(kept, indent=1))
    return {"links": kept}


def save_answer(paths: Paths, asked: dict[str, Any]) -> dict[str, Any]:
    """Your own answer to one question of this form, into the bank under the question's exact wording."""
    got = asked_form(paths, asked)
    label = str(asked.get("label") or "")
    question = next((q for q in (got[1].get("questions") or []) if q.get("label") == label), None) if got else None
    if not question:
        raise Refused("that question isn't on a form read for this job")
    name = bank_file(question)[1]
    if name is None:
        raise Refused("this one is yours to answer on the form itself; it isn't saved")
    # a lone "\r" is a new line once the file is read back, so it has to be checked as one
    text = str(asked.get("answer") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text or len(text) > MAX_ANSWER or RESERVED.search(text):
        raise Refused("write a plain answer: no headings or lines such as 'Status:', up to 4000 characters")

    path = paths.reference / "answers" / name
    old = path.read_text() if path.exists() else f"# {name[:-3].replace('-', ' ').capitalize()}\n"
    chunks = re.split(r"(?m)^(?=## )", old)
    seen = f'Seen as: "{" ".join(label.replace(chr(34), chr(39)).split())}"'
    body = f"Answer: {text}" if "\n" not in text else text
    for i, chunk in enumerate(chunks[1:], 1):
        wordings = re.search(r"(?m)^Seen as:(.*)$", chunk)
        if wordings and plain(label) in {plain(s) for s in re.findall(r'"([^"]+)"', wordings.group(1))}:
            title = chunk.partition("\n")[0]
            used = [x for x in chunk.splitlines() if x.startswith("Used:")]
            head = [title, "Status: approved", *used, wordings.group(0)]
            chunks[i] = "\n".join(head) + f"\n\n{body}\n\n"
            break
    else:
        entry = f"## {' '.join(label.split())[:80]}\nStatus: approved\n{seen}\n\n{body}\n"
        chunks.append(("\n" if not chunks[-1].endswith("\n\n") else "") + entry)

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.with_name(f"{path.name}.bak-{dt.datetime.now():%Y%m%d-%H%M%S}").write_text(old)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("".join(chunks))
    os.replace(tmp, path)
    return {"ok": True}


def describe(paths: Paths, file: Path, form: dict[str, Any], card: dict[str, str]) -> dict[str, Any]:
    bank = paths.reference / "answers"
    questions = [
        {
            "label": str(q.get("label") or ""),
            "required": bool(q.get("required")),
            "type": str(q.get("type") or ""),
            "options": [str(o) for o in (q.get("options") or [])],
            **answer(q, bank),
        }
        for q in form.get("questions") or []
    ]
    questions.sort(key=lambda q: not q["required"])  # stable: the form's order within each
    return {
        "found": True,
        "title": str(form.get("title") or ""),
        "board": str(form.get("board") or ""),
        "platform": str(form.get("platform") or ""),
        "url": str(form.get("url") or ""),
        "folder": str(paths.shown(file.parent)),
        "compare": compare(card, form),
        "others": [x for x in form.get("others") or [] if web(str(x.get("url") or ""))],
        "links": saved_links(file),
        "questions": questions,
    }
