"""The files the pages may read and write through the server, and nothing else.

A path is named the way the pages name it: relative to the home folder, or absolute for a file the config
keeps outside it. Only the files below (and the dated `.bak-YYYYMMDD` copies beside them) are reachable.
"""

import os
import re
import threading
from pathlib import Path

from rtk_core.config import Config, ConfigError
from rtk_core.paths import Paths

MAX_BYTES = 8 * 1024 * 1024
BACKUP = re.compile(r"\.bak-\d{8}$")


class NotAllowed(Exception):
    """A path that isn't one of the pages' files."""


class Files:
    def __init__(self, paths: Paths) -> None:
        self.paths = paths
        self.lock = threading.Lock()

    def kinds(self) -> dict[str, str]:
        """{the pages' kind: its path as they name it}, from the config as it is now."""
        try:
            cfg = Config.load(self.paths.config)
            applied, signals = cfg.plugin_settings("applied"), cfg.plugin_settings("company_signals")
            eligibility = cfg.plugin_settings("eligibility")
        except (ConfigError, OSError, ValueError):
            applied, signals, eligibility = {}, {}, {}  # a broken config must stay editable
        chosen = {
            "applications": applied.get("table") or "reference/applications.csv",
            "rating": signals.get("ratings_file") or "reference/company-ratings.csv",
            "layoff": str(Path(signals.get("layoffs_dir") or "reference/layoffs") / "manual.csv"),
            "profile": eligibility.get("profile") or "reference/applicant-profile.toml",
        }
        out = {kind: self.shown(self.paths.resolve(p)) for kind, p in chosen.items()}
        return {**out, "config": "toolkit.toml", "pagedata": "jobs/marks.json"}

    def shown(self, path: Path) -> str:
        try:
            return path.relative_to(self.paths.home).as_posix()
        except ValueError:
            return path.as_posix()

    def resolve(self, name: str) -> Path:
        base = BACKUP.sub("", name)
        if base not in self.kinds().values():
            raise NotAllowed(name)
        return self.paths.resolve(name)

    def is_dir(self, name: str) -> bool:
        """Whether `name` is a folder on the way to one of the files, and exists."""
        prefix = name.rstrip("/") + "/"
        return any(p.startswith(prefix) for p in self.kinds().values()) and self.paths.resolve(name).is_dir()

    def make_dir(self, name: str) -> None:
        prefix = name.rstrip("/") + "/"
        if not any(p.startswith(prefix) for p in self.kinds().values()):
            raise NotAllowed(name)
        self.paths.resolve(name).mkdir(parents=True, exist_ok=True)

    def listing(self, folder: str) -> list[str]:
        """The reachable files directly in `folder` ("" is the home folder) that exist."""
        out: list[str] = []
        for name in sorted(set(self.kinds().values())):
            parent = name.rpartition("/")[0]
            if parent != folder.rstrip("/"):
                continue
            path = self.paths.resolve(name)
            if path.is_file():
                out.append(path.name)
            if path.parent.is_dir():
                out += sorted(p.name for p in path.parent.glob(path.name + ".bak-*") if BACKUP.search(p.name))
        return out

    def read(self, name: str) -> tuple[bytes, int] | None:
        """(content, last change in milliseconds), or None when the file isn't there."""
        path = self.resolve(name)
        if not path.is_file():
            return None
        return path.read_bytes(), int(path.stat().st_mtime * 1000)

    def write(self, name: str, data: bytes) -> None:
        if len(data) > MAX_BYTES:
            raise NotAllowed(f"{name}: too large")
        path = self.resolve(name)
        with self.lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
