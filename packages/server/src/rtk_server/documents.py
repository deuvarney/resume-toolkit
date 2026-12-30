"""The document editor's side: read a resume or letter .txt, check and preview unsaved text, and save it.
A document that already has a PDF may have been sent, so changing it needs a clear yes."""

import csv
import datetime as dt
import os
import re
import shutil
from pathlib import Path
from typing import Any

from rtk_core.api import Context, Resume
from rtk_core.paths import Paths
from rtk_core.plugins import create
from rtk_documents import rules as profiles
from rtk_documents import sent as marks
from rtk_documents.cli import DEFAULTS, lint
from rtk_documents.linters import lengths
from rtk_documents.parse import is_cover_letter, parse_letter, parse_resume

from . import coverage
from .commands import BadRequest, document


class Frozen(BadRequest):
    """The document was probably sent and the request didn't confirm the change."""


def company_key(name: str) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", name.lower())
    return re.sub(r"\b(the|inc|llc|ltd|corp|corporation|co|company)\b", " ", words).replace(" ", "")


def logged_companies(log: Path) -> dict[str, str]:
    """{company key: the name as your application log writes it}."""
    try:
        with log.open(newline="", encoding="utf-8-sig") as f:
            names = [(row.get("company") or "").strip() for row in csv.DictReader(f)]
    except (OSError, UnicodeError, csv.Error):
        return {}
    return {company_key(n): n for n in names if n}


def describe(paths: Paths, path: Path, logged: dict[str, str]) -> dict[str, Any]:
    """A document as people think of it: company, resume or letter, and which version."""
    kind = "Cover letter" if "cover" in path.stem.lower() else "Resume"
    rel = path.relative_to(paths.home)
    folder = rel.parts[1] if rel.parts[0] == "tailored" and len(rel.parts) > 2 else ""
    variant = re.sub(r"(?i)^.*?(resume|cover[ _-]?letter)[ _-]*", "", path.stem)
    if folder and company_key(variant).startswith(company_key(folder)):
        variant = variant[len(folder) :]
    if not folder:
        variant = re.sub(r"(?i)^base\b", "", variant)
        company = "Base documents" if rel.parts[0] == "base" else "Other"
    else:
        company = logged.get(company_key(folder), folder)
    return {
        "path": rel.as_posix(),
        "company": company,
        "key": company_key(folder),
        "type": kind,
        "variant": variant.replace("_", " ").replace("-", " ").strip(),
        "made": [s for s in (".pdf", ".png", ".html", ".docx") if path.with_suffix(s).is_file()],
        "marked": (marked := marked_on(paths, path)),
        "sent": bool(marked) or bool(folder) and company_key(folder) in logged and path.with_suffix(".pdf").is_file(),
    }


def marked_on(paths: Paths, path: Path) -> str:
    try:
        return marks.marked(paths.home, path)
    except ValueError as e:
        raise BadRequest(f"can't tell which documents are marked as sent: {e}") from None


def set_mark(paths: Paths, name: str, on: bool) -> dict[str, Any]:
    """Mark a rendered document as sent, or take the mark off."""
    path = document(paths, name)
    if on and not any(path.with_suffix(s).is_file() for s in (".pdf", ".docx")):
        raise BadRequest("generate the PDF or the Word copy first: the mark locks the file you sent")
    marked_on(paths, path)  # an unreadable record is reported, not replaced
    return {"marked": marks.mark(paths.home, path, on)}


def posting_coverage(
    paths: Paths, name: str, text: str, chosen: str, vocabulary: list[str], logged: dict[str, str]
) -> dict[str, Any]:
    """The skills a saved posting names: those `text` mentions, and those it doesn't. The posting is one of the
    document's company; with none for it, recent ones are offered and nothing is compared until one is picked."""
    about = describe(paths, document(paths, name), logged)
    found = coverage.postings(paths, about["key"], company_key) if about["key"] else []
    matched = bool(found)
    offered = found or coverage.recent(paths)
    pick = next((p for p in offered if p["id"] == chosen), found[0] if matched else None)
    mentioned, missing = coverage.compare(coverage.body(pick), text, vocabulary, pick["company"]) if pick else ([], [])
    if not offered:
        note = "No saved postings yet. Run the job watcher, and the postings it saves appear here."
    elif matched:
        note = "" if mentioned or missing else "No skill names were recognized in this posting."
    elif not about["key"]:
        note = "This document isn't tied to a company. Choose a saved job to check it against."
    else:
        note = f"No saved posting for {about['company']}. Choose another saved job to check it against."
    return {
        "postings": [{"id": p["id"], "title": p["title"], "company": p["company"]} for p in offered],
        "posting": pick["id"] if pick else "",
        "matched": matched,
        "mentioned": mentioned,
        "missing": missing,
        "note": note,
    }


def keep_copy(path: Path, suffix: str = ".pdf") -> None:
    """A copy of the PDF (or Word file) about to be replaced, in previous/ beside it."""
    made = path.with_suffix(suffix)
    if made.is_file():
        folder = path.parent / "previous"
        folder.mkdir(exist_ok=True)
        shutil.copy2(made, folder / f"{path.stem}.{dt.datetime.now():%Y%m%d-%H%M%S}{suffix}")


def read(paths: Paths, name: str) -> dict[str, Any]:
    path = document(paths, name)
    return {
        "path": name,
        "text": path.read_text(),
        "pdf": path.with_suffix(".pdf").is_file(),
        "docx": path.with_suffix(".docx").is_file(),
        "marked": marked_on(paths, path),
    }


def preview(
    ctx: Context, name: str, text: str, chosen: str | None = None, changes: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The page, section lengths and checker findings for `text`, under the chosen rules and any unsaved
    changes to them. Nothing is written."""
    docs = {**DEFAULTS, **(ctx.config.section("documents") if ctx.config else {})}
    path = ctx.paths.home / name
    kind = "letter" if is_cover_letter(path, text) else "resume"
    doc = parse_letter(text) if kind == "letter" else parse_resume(text)
    fmt = create("format", docs[f"{kind}_format"], ctx)
    profile = profiles.resolve(ctx, path, kind, chosen)
    if changes and (changes.get("rules") or changes.get("design")):
        base = profile or {"rules": {}, "design": {}}
        rules = {**base["rules"], **changes.get("rules", {})}
        design = {**base["design"], **changes.get("design", {})}
        profiles.validate(kind, rules, design)
        profile = {**base, "rules": rules, "design": design}
    issues = lint(ctx, docs, doc, fmt, profile=profile)  # sets fmt's limits from the rules
    if isinstance(doc, Resume):
        rows = [list(r) for r in lengths(doc, fmt)]
    else:
        limit = profile["rules"].get("max_words", 0) if profile else 0
        rows = [["words", profiles.letter_counts(doc)["words"], limit]]
    return {
        "kind": kind,
        "html": profiles.styled(fmt.build_html(doc), profile),
        "lengths": rows,
        "issues": [{"level": i.level, "where": i.where, "message": i.message} for i in issues],
    }


def rules_for(ctx: Context, name: str) -> dict[str, Any]:
    """What the editor needs to offer rules for a document: the profiles of its kind and the fields."""
    path = document(ctx.paths, name)
    kind = "letter" if is_cover_letter(path, path.read_text()) else "resume"
    found, problems = profiles.catalog(ctx)
    fields = [
        {"table": table, "key": key, "type": list(t) if isinstance(t, tuple) else t, "label": label}
        for table, specs in (("rules", profiles.specs(kind)), ("design", profiles.design_specs(kind)))
        for key, (t, label) in specs.items()
    ]
    chosen = profiles.assigned(ctx).get(name, "")
    return {
        "kind": kind,
        "profiles": [p for p in found.values() if p["doc_type"] == kind],
        "assigned": chosen if chosen in found else "",
        "fields": fields,
        "layouts": profiles.layouts(ctx, kind),
        "problems": problems,
    }


def save(
    paths: Paths, name: str, text: str, *, logged: dict[str, str], new: bool = False, sent_ok: bool = False
) -> None:
    if not text.strip():
        raise BadRequest("the document is empty")
    if new:
        path = (paths.home / name).resolve()
        inside = any(path.is_relative_to(f.resolve()) for f in (paths.tailored, paths.base))
        if not name.endswith(".txt") or not inside:
            raise BadRequest("save the copy as a .txt under tailored/ or base/")
        if path.exists() or path.with_suffix(".pdf").exists():
            raise BadRequest(f"{name} already exists")
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        path = document(paths, name)
        if path.read_text() == text:
            return
        if day := marked_on(paths, path):
            raise BadRequest(f"marked as sent on {day}: use Save as a copy")
        if describe(paths, path, logged)["sent"] and not sent_ok:
            raise Frozen("your application log has this company, so this document was probably sent")
        backup = path.with_name(f"{path.name}.bak-{dt.date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
