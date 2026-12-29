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
from rtk_documents.cli import DEFAULTS, lint
from rtk_documents.linters import lengths
from rtk_documents.parse import is_cover_letter, parse_letter, parse_resume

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
        "sent": bool(folder) and company_key(folder) in logged and path.with_suffix(".pdf").is_file(),
    }


def keep_pdf(path: Path) -> None:
    """A copy of the PDF about to be replaced, in previous/ beside it."""
    pdf = path.with_suffix(".pdf")
    if pdf.is_file():
        folder = path.parent / "previous"
        folder.mkdir(exist_ok=True)
        shutil.copy2(pdf, folder / f"{path.stem}.{dt.datetime.now():%Y%m%d-%H%M%S}.pdf")


def read(paths: Paths, name: str) -> dict[str, Any]:
    path = document(paths, name)
    return {"path": name, "text": path.read_text(), "pdf": path.with_suffix(".pdf").is_file()}


def preview(ctx: Context, name: str, text: str) -> dict[str, Any]:
    """The page, section lengths and checker findings for `text`. Nothing is written."""
    docs = {**DEFAULTS, **(ctx.config.section("documents") if ctx.config else {})}
    kind = "letter" if is_cover_letter(ctx.paths.home / name, text) else "resume"
    doc = parse_letter(text) if kind == "letter" else parse_resume(text)
    fmt = create("format", docs[f"{kind}_format"], ctx)
    rows = lengths(doc, fmt) if isinstance(doc, Resume) else []
    issues = lint(ctx, docs, doc, fmt)
    return {
        "kind": kind,
        "html": fmt.build_html(doc),
        "lengths": [list(r) for r in rows],
        "issues": [{"level": i.level, "where": i.where, "message": i.message} for i in issues],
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
        if describe(paths, path, logged)["sent"] and not sent_ok:
            raise Frozen("your application log has this company, so this document was probably sent")
        backup = path.with_name(f"{path.name}.bak-{dt.date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
