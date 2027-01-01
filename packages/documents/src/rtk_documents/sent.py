"""Documents you marked as sent: each .txt, and the files rendered from it, must stay as they are.
Kept in <home>/reference/sent.json as {path under the home folder: the day you marked it}."""

import datetime as dt
import json
import os
from pathlib import Path


def _file(home: Path) -> Path:
    return home / "reference" / "sent.json"


def marks(home: Path) -> dict[str, str]:
    """Every mark. A file that can't be read raises ValueError: a lock must not quietly disappear."""
    try:
        found = json.loads(_file(home).read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(found, dict):
        raise ValueError(f"{_file(home)} should hold an object")
    return {str(k): str(v) for k, v in found.items()}


def _key(home: Path, path: Path) -> str:
    resolved, root = path.resolve(), home.resolve()
    if resolved.is_relative_to(root):
        return resolved.relative_to(root).as_posix()
    # a folder of the home that is a link to somewhere else: the document is still the home's, under its own name
    named, top = Path(os.path.normpath(path.absolute())), Path(os.path.normpath(home.absolute()))
    return named.relative_to(top).as_posix() if named.is_relative_to(top) else ""


def marked(home: Path, path: Path) -> str:
    """The day `path` was marked as sent, or ""."""
    return marks(home).get(_key(home, path), "")


def mark(home: Path, path: Path, on: bool) -> str:
    """Mark or unmark a document under the home folder; returns the day now recorded."""
    found, key = marks(home), _key(home, path)
    if not key:
        raise ValueError(f"{path} is outside the home folder")
    if on:
        found.setdefault(key, dt.date.today().isoformat())
    else:
        found.pop(key, None)
    target = _file(home)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, target)
    return found.get(key, "")
