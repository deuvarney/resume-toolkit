"""The toolkit's commands, run one at a time for the Toolkit page. The list is fixed; a request only picks a
name and the few values each one takes, which are checked here. Nothing goes through a shell."""

import collections
import datetime as dt
import os
import re
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from rtk_core.paths import Paths

# run an installed console script with this interpreter (no dependence on PATH or `uv run`)
# SETUP restores Ctrl-C handling: a server started in the background would pass "ignore it" on to the command.
SETUP = "import signal, sys; signal.signal(signal.SIGINT, signal.default_int_handler); "
LAUNCH = SETUP + (
    "from importlib.metadata import entry_points; name = sys.argv.pop(1); sys.argv[0] = name; "
    "sys.exit(next(iter(entry_points(group='console_scripts', name=name))).load()())"
)
OUTPUT_LINES = 400
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
PROFILE = re.compile(r"[A-Za-z0-9_.-]+")


class BadRequest(Exception):
    """A request the page should be told about."""


class Busy(BadRequest):
    """Another command is still running."""


def under_home(paths: Paths, name: str) -> Path | None:
    """`name` as a path under tailored/ or base/, or None if it leads anywhere else. It keeps the home folder
    as written: a home reached through a link would otherwise no longer look like it holds its own files."""
    path = Path(os.path.normpath(paths.home / name))
    real = path.resolve()
    inside = any(real.is_relative_to(folder.resolve()) for folder in (paths.tailored, paths.base))
    return path if inside and path.is_relative_to(os.path.normpath(paths.home)) else None


def document(paths: Paths, name: Any) -> Path:
    """A resume or letter .txt under tailored/ or base/."""
    if not isinstance(name, str) or not name.endswith(".txt"):
        raise BadRequest("pick a .txt document")
    path = under_home(paths, name)
    if path is None or not path.is_file():
        raise BadRequest(f"{name} isn't a document under tailored/ or base/")
    return path


def _number(body: dict[str, Any], key: str) -> int | None:
    value = body.get(key)
    if value in (None, ""):
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise BadRequest(f"{key} must be a whole number, 1 or more")
    return value


def _profile(body: dict[str, Any]) -> list[str]:
    name = body.get("profile")
    if not name:
        return []
    if not isinstance(name, str) or not PROFILE.fullmatch(name):
        raise BadRequest("unknown profile name")
    return [f"--profile={name}"]


def argv_for(paths: Paths, body: dict[str, Any]) -> list[str]:
    """[console script, arguments...] for a request {"name": ..., ...}."""
    name = body.get("name")
    fixed = {
        "check": ["toolkit", "check"],
        "plugins": ["toolkit", "plugins"],
        "version": ["toolkit", "version"],
        "applications": ["applications"],
        "signals": ["company-signals", "--check"],
        "unrated": ["company-signals", "--unrated"],
        "catalog": ["ats", "catalog"],
        "tidy": ["applications", "--write"],  # backs the log up first
        "harvest": ["ats", "harvest"],  # its own company and request caps apply
    }
    if name in fixed:
        return list(fixed[name])
    if name == "init":
        # the sample files are fictional: only for a home that has no config yet
        if paths.config.exists():
            raise BadRequest("this home folder is already set up")
        return ["toolkit", "init"]
    if name == "run":
        argv = ["jobwatch", "--no-open", *_profile(body)]
        days = _number(body, "days")
        if days is not None:
            if days not in (1, 3, 7):
                raise BadRequest("days must be 1, 3 or 7")
            argv.append(f"--days={days}")
        if sources := body.get("sources"):
            names = [s.strip() for s in sources.split(",")] if isinstance(sources, str) else []
            if not names or not all(PROFILE.fullmatch(s) for s in names):
                raise BadRequest("sources must be names separated by commas")
            argv.append(f"--sources={','.join(names)}")
        if (max_pages := _number(body, "max_pages")) is not None:
            argv.append(f"--max-pages={max_pages}")
        if (max_jobs := _number(body, "max_jobs")) is not None:
            argv.append(f"--max-jobs={max_jobs}")
        if body.get("dry_run"):
            argv.append("--dry-run")
        return argv
    if name == "rebuild":
        day = body.get("day")
        if not isinstance(day, str) or not DAY.fullmatch(day):
            raise BadRequest("pick a day")
        try:
            dt.date.fromisoformat(day)
        except ValueError:
            raise BadRequest("pick a day") from None
        return ["jobwatch", "--no-open", *_profile(body), f"--rebuild={day}"]
    if name == "lint":
        return ["resume-lint", str(document(paths, body.get("path")))]
    if name == "render":
        path = document(paths, body.get("path"))
        if body.get("word"):
            return ["resume-render", str(path), "--renderers=docx", "--no-lint"]
        if path.with_suffix(".pdf").exists() and not body.get("overwrite"):
            raise BadRequest("a PDF already exists")
        return ["resume-render", str(path)]
    if name == "fetch":
        url = body.get("url") or ""
        company, title = (str(body.get(k) or "").strip() for k in ("company", "title"))
        if url and (not isinstance(url, str) or not re.fullmatch(r"https?://[^\s]+", url)):
            url = None
        if url is None or not (url or (company and title)):
            raise BadRequest("paste one http(s) link to a job")
        argv = ["ats", "fetch"] + ([url] if url else [])
        if company and title:  # "=" keeps a value that starts with "-" from reading as an option
            argv += [f"--company={company[:120]}", f"--title={title[:200]}"]
        if isinstance(body.get("location"), str) and body["location"].strip():
            argv.append(f"--location={body['location'].strip()[:120]}")
        if re.fullmatch(r"\d{4}-\d\d-\d\d.{0,20}", str(body.get("posted") or "")):
            argv.append(f"--posted={str(body['posted'])[:10]}")
        return argv
    if name == "eligibility":
        postings = sorted(str(p) for p in (paths.jobs / "postings").glob("*.md"))
        if not postings:
            raise BadRequest("there are no saved postings yet")
        return ["eligibility", *postings]
    raise BadRequest("unknown command")


class Runner:
    """At most one command at a time; its output is kept for the page to read."""

    def __init__(self, paths: Paths) -> None:
        self.paths = paths
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.lines: collections.deque[str] = collections.deque(maxlen=OUTPUT_LINES)
        self.name, self.number = "", 0
        self.reader: threading.Thread | None = None

    def running(self) -> bool:
        return self.reader is not None and self.reader.is_alive()

    def start(self, body: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            if self.running():
                raise Busy(f"{self.name} is still running")
            argv = argv_for(self.paths, body)
            env = {**os.environ, "RESUME_TOOLKIT_HOME": str(self.paths.home), "PYTHONUNBUFFERED": "1"}
            cwd = self.paths.repo if self.paths.repo.is_dir() else None
            self.lines = collections.deque(maxlen=OUTPUT_LINES)
            self.name, self.number = str(body["name"]), self.number + 1
            self.process = subprocess.Popen(
                [sys.executable, "-c", LAUNCH, *argv],
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                start_new_session=True,  # Ctrl-C in the server's terminal is passed on by stop(), once
            )
            self.reader = threading.Thread(target=self._read, args=(self.process, self.lines), daemon=True)
            self.reader.start()
            return self.status()

    @staticmethod
    def _read(process: "subprocess.Popen[str]", lines: "collections.deque[str]") -> None:
        assert process.stdout is not None
        with process.stdout:
            for line in process.stdout:
                lines.append(line.rstrip("\n"))
        process.wait()

    def status(self) -> dict[str, Any]:
        running = self.running()
        code = None if running or self.process is None else self.process.returncode
        return {"name": self.name, "number": self.number, "running": running, "code": code, "output": list(self.lines)}

    def stop(self) -> None:
        """Ask the command to stop, as Ctrl-C would: a watcher run keeps what it has checked."""
        if self.running() and self.process is not None:
            self.process.send_signal(signal.SIGINT)

    def wait(self, timeout: float | None = None) -> None:
        if self.reader is not None:
            self.reader.join(timeout)
