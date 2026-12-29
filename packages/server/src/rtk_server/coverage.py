"""Which of the skills a saved posting names a document mentions, and which it doesn't. It only reports:
whether a skill belongs on a resume is the person's call, and nothing here writes."""

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from rtk_core.paths import Paths
from rtk_core.util import SKILL_SPELLING

# usual names that need no respelling, so they aren't in SKILL_SPELLING
COMMON = [
    "Python",
    "Java",
    "Kotlin",
    "Scala",
    "Ruby",
    "Rails",
    "PHP",
    "Go",
    "Rust",
    "Swift",
    "C#",
    "C++",
    ".NET",
    "React",
    "Angular",
    "Vue",
    "Svelte",
    "Next.js",
    "Node.js",
    "Express",
    "Django",
    "Flask",
    "Spring",
    "AWS",
    "Azure",
    "GCP",
    "Docker",
    "Kubernetes",
    "Terraform",
    "Ansible",
    "Jenkins",
    "Linux",
    "Kafka",
    "Spark",
    "Snowflake",
    "Airflow",
    "PostgreSQL",
    "Redshift",
    "Tailwind",
    "Webpack",
    "Vite",
    "Jest",
    "Cypress",
    "Playwright",
    "Selenium",
    "Datadog",
    "Splunk",
    "Grafana",
    "Prometheus",
    "CI/CD",
    "Microservices",
]
# other ways to write the same skill, so one is found under either
ALIASES = {
    "postgres": "PostgreSQL",
    "node": "Node.js",
    "nodejs": "Node.js",
    "k8s": "Kubernetes",
    "golang": "Go",
    "reactjs": "React",
}
# ordinary words as well as names: only the written case counts
CASED = {"REST", "Rails", "Rust", "Swift", "Spark", "Express", "Spring", "Sass", "Wix"}


def _pattern(name: str) -> re.Pattern[str]:
    cased = len(name) <= 3 or name in CASED
    others = {k for table in (SKILL_SPELLING, ALIASES) for k, v in table.items() if v == name}
    spellings = {name} if cased else {name, *others}
    body = "|".join(re.escape(s) for s in sorted(spellings, key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z0-9+#.])(?:{body})(?![A-Za-z0-9+#]|\.[A-Za-z0-9])", 0 if cased else re.I)


def resume_skills(text: str) -> list[str]:
    """The items on the document's own skills lines ("Category: a | b")."""
    return [
        item.strip()
        for line in text.splitlines()
        if "|" in line and ":" in line and line.lstrip().startswith("➢")
        for item in line.split(":", 1)[1].split("|")
        if item.strip()
    ]


def compare(posting: str, document: str, vocabulary: Iterable[str]) -> tuple[list[str], list[str]]:
    """(named in both, named only in the posting), from every skill name known."""
    names: dict[str, str] = {}
    for name in [*SKILL_SPELLING.values(), *COMMON, *vocabulary, *resume_skills(document)]:
        usual = ALIASES.get(name.lower()) or SKILL_SPELLING.get(name.lower()) or name
        names.setdefault(usual.lower(), usual)
    mentioned: list[str] = []
    missing: list[str] = []
    for name in sorted(names.values(), key=str.lower):
        rx = _pattern(name)
        if rx.search(posting):
            (mentioned if rx.search(document) else missing).append(name)
    return mentioned, missing


def postings(paths: Paths, key: str, company_key: Any) -> list[dict[str, Any]]:
    """The saved postings of one company, newest first. Each starts "# title — company"."""
    found = []
    for path in (paths.jobs / "postings").glob("*.md"):
        try:
            text = path.read_text()
        except (OSError, UnicodeError):
            continue
        title, _, company = text.partition("\n")[0].lstrip("# ").rpartition(" — ")
        if title and company_key(company) == key:
            found.append({"id": path.name, "title": title, "text": text, "when": _when(path)})
    return sorted(found, key=lambda p: (-p["when"], p["id"]))


def _when(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0
