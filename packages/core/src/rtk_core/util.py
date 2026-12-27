"""Small helpers several packages share."""

import datetime as dt
import html
import json
import os
import re
import urllib.parse


def write_atomic(path, text):
    """Write via a temp file + rename, so a reader (the live page) or a crash
    never sees a half-written file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def load_json(path, default):
    """A JSON file's value, or `default` when it's missing or unreadable. For state
    the caller writes back, use load_state() instead: it never hides a broken file."""
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except (json.JSONDecodeError, UnicodeDecodeError):
        return default


class CorruptFile(Exception):
    """A state file that exists but can't be read. `aside` is where it was moved to."""

    def __init__(self, path, error, aside=None):
        self.path, self.error, self.aside = path, error, aside
        where = f"; moved it to {aside.name} so nothing overwrites it" if aside else ""
        super().__init__(f"{path} can't be read ({error}){where}")


def load_state(path, default, move_aside=True):
    """Like load_json, but a file that exists and can't be parsed raises CorruptFile
    instead of quietly becoming `default` (which the caller would then save over it).
    With move_aside, the broken file is first renamed to <name>.corrupt-<time>."""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        aside = None
        if move_aside:
            aside = path.with_name(f"{path.name}.corrupt-{dt.datetime.now():%Y%m%d-%H%M%S}")
            os.replace(path, aside)
        raise CorruptFile(path, e, aside) from None


def days_between(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def text(fragment):
    """HTML fragment -> plain text on one line."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment or "")).split())


# Job boards title-case skill tags ("Next.Js", "Ci/Cd", "Graphql"). skill_name()
# restores the usual spelling: known names from SKILL_SPELLING, ".js"/".NET"
# suffixes, and short Title-case tokens (2-3 letters) read as acronyms unless
# they're ordinary words or names in SKILL_WORDS.
SKILL_SPELLING = {
    s.lower(): s
    for s in [
        "GraphQL",
        "MySQL",
        "PostgreSQL",
        "NoSQL",
        "TypeScript",
        "JavaScript",
        "GitHub",
        "GitLab",
        "OpenAI",
        "LangChain",
        "RabbitMQ",
        "MongoDB",
        "DynamoDB",
        "OAuth",
        "gRPC",
        "tRPC",
        "WebSockets",
        "WebSocket",
        "iOS",
        "macOS",
        "DevOps",
        "DevSecOps",
        "MLOps",
        "LLMOps",
        "GenAI",
        "SDKs",
        "APIs",
        "LLMs",
        "SaaS",
        "REST",
        "RESTful",
        "SQLAlchemy",
        "pytest",
        "mypy",
        "NumPy",
        "PyTorch",
        "TensorFlow",
        "FastAPI",
        "jQuery",
        "SCSS",
        "Sass",
        "SvelteKit",
        "OpenTelemetry",
        "OpenShift",
        "Elasticsearch",
        "OpenSearch",
        "BigQuery",
        "ClickHouse",
        "PagerDuty",
        "SageMaker",
        "CloudFormation",
        "CloudWatch",
        "EventBridge",
        "uv",
        "dbt",
        "npm",
        "pnpm",
        "Neo4j",
        "EC2",
        "S3",
        "K8s",
        "JSON",
        "YAML",
        "HTML",
        "CSS",
        "HTTP",
        "HTTPS",
        "Redis",
        "gRPC",
        "LLM",
        "NestJS",
        "NextJS",
        "VS",
        "WordPress",
        "PySpark",
        "PHPUnit",
        "OCaml",
        "ESLint",
        "SQLite",
        "MariaDB",
        "CockroachDB",
        "AppSync",
        "LaunchDarkly",
        "HubSpot",
        "Salesforce",
        "ServiceNow",
        "GitOps",
        "ArgoCD",
        "FinOps",
        "IoT",
        "IPv4",
        "IPv6",
        "IaC",
        "DoD",
        "OWASP",
        "WCAG",
        "FHIR",
        "RBAC",
        "ABAC",
        "HIPAA",
        "Nx",
        "Wix",
    ]
}
SKILL_SPELLING["google ad manager"] = "Google Ad Manager"
SKILL_WORDS = {
    w.lower()
    for w in [
        "Go",
        "Git",
        "Vue",
        "Bun",
        "Gin",
        "Jax",
        "Elm",
        "and",
        "or",
        "of",
        "for",
        "the",
        "to",
        "in",
        "on",
        "as",
        "at",
        "by",
        "Web",
        "App",
        "Bot",
        "Big",
        "Low",
        "New",
        "Key",
        "Raw",
        "Run",
        "Log",
        "Map",
        "Set",
        "Tag",
        "Hub",
        "Lab",
        "Ops",
        "Pub",
        "Sub",
        "Do",
        "Use",
        "Air",
        "Bit",
        "Box",
        "Fly",
        "Hat",
        "Red",
        "Sun",
        "Ace",
        "Arm",
        "Ant",
        "End",
        "Non",
        "Bus",
        "Sim",
        "Top",
        "Now",
        "Win",
        "Fx",
    ]
}


def skill_name(skill):
    """One skill tag in its usual spelling: "Next.Js" -> "Next.js", "Ci/Cd" -> "CI/CD"."""
    s = " ".join((skill or "").split())
    if s.lower() in SKILL_SPELLING:
        return SKILL_SPELLING[s.lower()]
    out = []
    for i, tok in enumerate(re.split(r"([A-Za-z]+)", s)):
        if i % 2 == 0:  # separators, digits, punctuation
            out.append(tok)
            continue
        low, prev = tok.lower(), "".join(out)
        if low == "x" and re.search(r"\d\.$", prev):  # "4.X" -> "4.x"
            out.append("x")
        elif prev.endswith(".") and low == "js":
            out.append("js")
        elif prev.endswith(".") and low == "net":
            out.append("NET")
        elif low in SKILL_SPELLING:
            out.append(SKILL_SPELLING[low])
        elif re.fullmatch(r"[A-Z][a-z]{1,2}", tok) and low not in SKILL_WORDS and not re.search(r"\d$", prev):
            out.append(tok.upper())
        else:
            out.append(tok)
    return "".join(out)


def skill_list(skills):
    """skill_name() on each tag, dropping repeats (case-insensitive), order kept."""
    seen, out = set(), []
    for x in skills:
        name = skill_name(x)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append(name)
    return out


def short(line, n=160):
    return line if len(line) <= n else line[: n - 1] + "…"


# A number with an optional K (thousands) or M (millions) right after it; "M" followed
# by a letter is a word ("Monthly"), not millions.
MONEY = re.compile(r"(\d+(?:\.\d+)?)\s*([Kk]|[Mm](?![A-Za-z]))?")
MONEY_MULT = {"K": 1000, "M": 1_000_000}


def money_numbers(salary):
    return [float(n) * MONEY_MULT.get(k.upper(), 1) for n, k in MONEY.findall((salary or "").replace(",", ""))]


# Above this an annual figure isn't a believable US salary (often another currency,
# e.g. "2M-5M Annually" in rupees): treated as not listed rather than scored.
MAX_PLAUSIBLE_SALARY = 1_500_000


def salary_range(salary):
    """(low, high) annual dollars from e.g. '110K-160K Annually', '$50-$70 Hourly' or
    '2M-5M Annually'; (0, 0) if none, or if the top is above MAX_PLAUSIBLE_SALARY."""
    nums = money_numbers(salary)
    if not nums:
        return 0, 0
    mult = 2080 if re.search(r"hour", salary, re.I) else 1
    low, high = int(min(nums) * mult), int(max(nums) * mult)
    return (0, 0) if high > MAX_PLAUSIBLE_SALARY else (low, high)


def salary_top(salary):
    """Top of the listed range as annual dollars, or 0 if not listed/parseable/implausible."""
    return salary_range(salary)[1]


def age_minutes(posted):
    """Minutes since posting from listing text ("2 Hours Ago"); 99999 if unknown."""
    p = (posted or "").lower()
    m = re.search(r"\b(\d+|an?)\s*(second|minute|hour|day|week|month)s?\b", p)
    if m:
        n = 1 if m.group(1) in ("a", "an") else int(m.group(1))
        return n * {"second": 0, "minute": 1, "hour": 60, "day": 1440, "week": 10080, "month": 43200}[m.group(2)]
    return 1440 if "yesterday" in p else 99999


def posted_text(when, now=None):
    """A datetime/date -> "N Hours Ago"/"N Days Ago" text, so every source's jobs
    sort and score by age the same way."""
    now = now or dt.datetime.now(dt.UTC)
    if isinstance(when, dt.date) and not isinstance(when, dt.datetime):
        when = dt.datetime(when.year, when.month, when.day, tzinfo=dt.UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.UTC)
    mins = max(0, int((now - when).total_seconds() // 60))
    if mins < 60:
        return f"{mins} Minutes Ago"
    if mins < 1440:
        return f"{mins // 60} Hours Ago"
    return f"{mins // 1440} Days Ago"


def local_iso(when):
    """A datetime/date -> local wall-clock ISO text "YYYY-MM-DDTHH:MM:SS" (no zone), the
    form `posted_at` / `found_at` are stored in. Dates count as local midnight."""
    if isinstance(when, dt.date) and not isinstance(when, dt.datetime):
        return dt.datetime(when.year, when.month, when.day).isoformat(timespec="seconds")
    if when.tzinfo is not None:
        when = when.astimezone().replace(tzinfo=None)
    return when.isoformat(timespec="seconds")


def posted_at_from(posted, found_at):
    """`posted_at` from listing text ("2 Hours Ago") read when the job was found:
    found time minus that age. "" when the text gives no age or found_at is unknown."""
    mins = age_minutes(posted)
    if mins >= 99999 or not found_at:
        return ""
    try:
        found = dt.datetime.fromisoformat(found_at)
    except ValueError:
        return ""
    return local_iso(found - dt.timedelta(minutes=mins))


def job_dates(j, day="", runs=()):
    """(posted_at, found_at) for a saved job, filling in what older day files lack:
    found_at from its run's start (or the run's HH:MM on `day`), posted_at from the
    listing text it had when found. Either can be "" when nothing says."""
    found = j.get("found_at") or ""
    if not found and day:
        at = next((r.get("started_at") or r.get("at") for r in runs if r.get("n") == j.get("run")), None)
        if at and "T" in at:
            found = at
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            found = f"{day}T{at}:00" if at and re.fullmatch(r"\d{2}:\d{2}", at) else f"{day}T00:00:00"
    posted = j.get("posted_at") or posted_at_from(j.get("posted"), found)
    return posted, found


def help_formatter():
    """rich-argparse's colored help if installed, plain argparse's otherwise."""
    try:
        from rich_argparse import RawDescriptionRichHelpFormatter

        return RawDescriptionRichHelpFormatter
    except ImportError:
        import argparse

        return argparse.RawDescriptionHelpFormatter


# Query parameters that only say where a click came from; the same posting with or
# without them is the same posting (#20).
TRACKING_PARAMS = re.compile(
    r"(?i)^(utm_\w+|gh_src|source|src|ref|referrer|lever-source(\[\])?|lever-origin|trk|trackingid|"
    r"gclid|fbclid|msclkid|mc_cid|mc_eid|_ga|_gl|campaign|medium|share_id|li_fat_id)$"
)


def norm_url(url):
    """A posting URL in one form, for comparing: no scheme, lowercase host without
    "www.", no trailing slash, no fragment, tracking parameters dropped, the rest
    sorted. "" for an empty or unreadable URL."""
    url = (url or "").strip()
    if not url:
        return ""
    try:
        parts = urllib.parse.urlsplit(url if "//" in url else "//" + url)
    except ValueError:
        return ""
    host = (parts.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    if parts.port and parts.port not in (80, 443):
        host += f":{parts.port}"
    path = urllib.parse.unquote(parts.path).rstrip("/")
    query = sorted(
        (k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)
    )
    return host + path + ("?" + urllib.parse.urlencode(query) if query else "")
