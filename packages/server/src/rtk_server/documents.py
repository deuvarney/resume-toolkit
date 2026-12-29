"""The document editor's side: read a resume or letter .txt, check and preview unsaved text, and save it.
A document that already has a PDF may have been sent, so changing it needs a clear yes."""

import datetime as dt
import os
import shutil
from typing import Any

from rtk_core.api import Context, Resume
from rtk_core.paths import Paths
from rtk_core.plugins import create
from rtk_documents.cli import DEFAULTS, lint
from rtk_documents.linters import lengths
from rtk_documents.parse import is_cover_letter, parse_letter, parse_resume

from .commands import BadRequest, document


class Frozen(BadRequest):
    """The document has a PDF and the request didn't confirm the change."""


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


def save(paths: Paths, name: str, text: str, *, new: bool = False, sent_ok: bool = False) -> None:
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
        if path.with_suffix(".pdf").exists() and not sent_ok:
            raise Frozen("this document has a PDF: if you sent it, save a copy instead")
        backup = path.with_name(f"{path.name}.bak-{dt.date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
