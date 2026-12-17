"""The plugin interfaces (plugin API version 1).

Job watcher plugins
  Source    finds jobs:            pages() yields listing pages, details() reads one job
  Check     decides about a job:   prefilter() on listing data, check() on the description
  Scorer    adds to the 0-100 fit score, and may annotate the job's card
  Output    shows results:         publish() during a run (live), finish() at the end

Document plugins
  Format    turns a parsed resume or letter into an HTML page, and owns its budgets
  Renderer  turns that page (or the parsed document) into a file: PDF, PNG, DOCX, Markdown
  Linter    checks a parsed resume against the format's rules

A job is a dict (see JOB_FIELDS); a job's check result is a dict (see
empty_check()). Plugins may add fields; they must not remove or rename these.
"""

import datetime as dt
import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .plugins import Plugin

JOB_FIELDS = (
    "id",
    "source",
    "title",
    "company",
    "url",
    "location",
    "workplace",
    "level",
    "salary",
    "posted",
    "top_skills",
    "industries",
)


# A job and a job's card (the results page row) are plain dicts; these names
# say which is which in signatures.
Job = dict[str, Any]
View = dict[str, Any]
# What Check.prefilter returns: None, DROP, NON_US, or ("reject", names, line).
Prefilter = str | tuple[str, list[str], str] | None
# A renderer's report: a note, nothing, or {"note": str, "pages": int}.
RenderNote = str | dict[str, Any] | None


class RateLimited(Exception):
    """A source hit its request cap or the site asked it to slow down: stop
    for this run; unchecked jobs are retried next run."""


def empty_check() -> dict[str, Any]:
    """has_required_section; blockers [(names, line)] reject the job; soft
    [(names, line, reason)] warn; flags [name] are mentions; less_preferred
    [(names, line)] mark it less preferred."""
    return {"has_required_section": True, "blockers": [], "soft": [], "flags": [], "less_preferred": []}


class Context:
    """What every plugin can use: paths, the config, a logger, and run hooks."""

    def __init__(
        self,
        paths: Any,
        config: Any = None,
        log: logging.Logger | None = None,
        dry_run: bool = False,
        today: dt.date | None = None,
    ) -> None:
        self.paths, self.config, self.dry_run = paths, config, dry_run
        self.log = log or logging.getLogger("rtk")
        self.today = today or dt.date.today()
        # source calls on_wait(seconds) before a long backoff sleep
        self.on_wait: Callable[[float], Any] | None = None
        # source calls on_error(message, exc=None) for a run error
        self.on_error: Callable[[str, BaseException | None], Any] | None = None

    def wait(self, seconds: float) -> None:
        if self.on_wait:
            self.on_wait(seconds)

    def error(self, message: str, exc: BaseException | None = None) -> None:
        if self.on_error:
            self.on_error(message, exc)
        else:
            self.log.error(message, exc_info=exc)


# --------------------------------------------------------------------- job watcher
@dataclass
class Page:
    number: int  # 1-based page (or board) number
    total: int  # best guess at the number of pages, for progress
    jobs: list[Job]  # job dicts with at least JOB_FIELDS; "id" unique across sources


class Source(Plugin):
    kind = "source"
    max_pages = 150  # the most pages a run may read; the engine caps --max-pages to it
    default_days = 1

    def pages(self, days: int, max_pages: int) -> Iterator[Page]:
        """Yield Page objects. Raise RateLimited to stop the run politely."""
        return iter(())

    def details(self, job: Job) -> tuple[list[str], dict[str, Any]]:
        """(description lines, extra fields) for one job, e.g. (lines, {"hq": ...}).
        Lines use "## " for headings and "• " for bullets."""
        return [], {}


DROP, NON_US = "drop", "non_us"


class Check(Plugin):
    kind = "check"

    def prefilter(self, job: Job) -> Prefilter:
        """On listing data, before the job page is opened. Return None (no
        opinion), DROP (not a candidate: never shown), NON_US (listed in the
        outside-the-US section), or ("reject", names, line)."""
        return None

    def check(self, job: Job, lines: list[str]) -> None:
        """On the description: add to job["check"] (see empty_check())."""

    def after_checks(self, job: Job) -> None:
        """After every check ran; e.g. set job["less_preferred"] for a match."""

    def annotate(self, view: View, job: Job) -> None:
        """Add fields to a job's card (view)."""


class Scorer(Plugin):
    kind = "scorer"

    def annotate(self, view: View, job: Job) -> None:
        """Add fields to a job's card before scoring (e.g. an "Applied" chip)."""

    def score(self, view: View, job: Job) -> tuple[float, list[str]]:
        """(points, [reasons]). Points from every scorer add up, then clamp to 0-100."""
        return 0, []


class Output(Plugin):
    kind = "output"

    def publish(
        self, label: str, day: str, state: dict[str, Any], views: list[View], live: dict[str, Any] | None
    ) -> str | None:
        """During a run, after every page/job. Return a URL to open, or None."""
        return None

    def finish(self, label: str, day: str, state: dict[str, Any], views: list[View]) -> str | None:
        """Once at the end of a run (or a --rebuild). Return a URL/path, or None."""
        return None


# ------------------------------------------------------------------------ documents
@dataclass
class Role:
    head: str  # "Acme Corp | Remote - Staff Software Engineer"
    dates: str = ""  # "JANUARY 2020 - CURRENT"
    bullets: list[str] = field(default_factory=list)


@dataclass
class Resume:
    name: str
    role: str
    contact: str
    summary: list[str]
    roles: list[Role]
    skills: list[str]  # ["➢ Frontend: React | ...", ...]
    education: list[str]  # raw lines
    sections: dict[str, list[str]]  # raw lines per section, as parsed


@dataclass
class Letter:
    blocks: list[list[str]]  # [[line, ...], ...] separated by blank lines
    text: str


@dataclass
class Issue:
    level: str  # "error" (must fix) or "warn" (look at it)
    rule: str  # linter name
    where: str  # "SUMMARY", "Acme Corp bullet 2", ...
    message: str


class Format(Plugin):
    kind = "format"
    doc_type = "resume"  # "resume" or "letter"
    budgets: dict[str, Any] = {}  # limits linters check (chars, bullet counts)

    def build_html(self, doc: Resume | Letter) -> str:
        """The full HTML page for a parsed Resume or Letter."""
        raise NotImplementedError


class Renderer(Plugin):
    kind = "renderer"
    extension = ""

    def render(self, doc: Resume | Letter, html_path: Path, out_path: Path) -> RenderNote:
        """Write out_path from the parsed document and/or its HTML page (already
        on disk at html_path). Return a short note for the report, None, or
        {"note": str, "pages": int} when the renderer knows the page count."""
        raise NotImplementedError


class Linter(Plugin):
    kind = "linter"

    def lint(self, resume: Resume, fmt: Format | None) -> list[Issue]:
        """[Issue] for a parsed Resume checked against Format `fmt`."""
        return []
