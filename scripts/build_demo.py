#!/usr/bin/env python3
"""Build the static demo site (GitHub Pages): the real results and preferences pages
on a fictional user with job listings from a few public company boards.

    uv run python scripts/build_demo.py [OUT_DIR] [--max-jobs N] [--reuse]

What it does (docs/demo-mode.md has the reasoning):
  1. Makes one home per demo profile (demo-homes/, git-ignored; --reuse skips steps 1-2 and
     re-scores the results saved there with the current config, with no requests to any board) from examples/user (the fictional user)
     plus demo/toolkit.toml. Nothing is read from user/ and nothing about a real user can get in.
  2. Runs jobwatch once in each home (--no-open) with that profile, on its own boards. The
     profiles score differently, so each is a different kind of run. Postings that list no pay get
     a made-up range (marked "(sample)") and the engine re-scores the saved results, so the pay
     filters have something to filter and the scores stay the engine's own.
  3. Writes OUT_DIR (default demo-site/, git-ignored): the pages; the combined results as the
     day's data; and data/runs.js with each profile's own results, which the page replays as a
     simulated run when a visitor picks a run type. Posting text is cut to a short excerpt that
     links back to the original; no saved postings, logs or state files are published.
  4. Adds demo-boot.js (own browser storage, no file access: opened from file:// the pages would
     otherwise share localStorage/IndexedDB with the visitor's real results page), demo.js and
     demo.css: a banner, the run picker and the simulated Prepare.

The finished site is checked (verify_site) before it replaces the old one: a site that is empty, missing
pieces, or carries text it should not is never published.

Exit codes: 0 built; 2 nothing to show (every board failed); 3 the built site failed its checks. On 2 and 3
the old site stays.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"
EXAMPLE_HOME = ROOT / "examples" / "user"
# profile -> (label, what is different about this run). The profiles are defined in demo/toolkit.toml.
RUNS = {
    "backend": (
        "Backend & platform",
        "Two infrastructure and developer-tools boards, default scoring: backend-only roles lose a few points.",
    ),
    "product": (
        "Product & frontend",
        "Two product-company boards, frontend-leaning scoring: frontend and full-stack titles gain points, "
        "backend-only roles lose more.",
    ),
    "fintech": (
        "Fintech, strict stack",
        "One fintech board, strict stack scoring: common skills (Git, CI/CD, APIs) earn no points, "
        "so only the real stack counts.",
    ),
}
ALL = ("all", "All boards", "The three runs together: what a profile that lists every board would show.")
PROFILES = tuple(RUNS)
HOMES = ROOT / "demo-homes"  # the saved results of the last build (git-ignored)
OUTPUTS = ROOT / "packages" / "outputs" / "src" / "rtk_outputs"
# published name -> the page's template in the repo, so a rebuild always has the current pages
PAGES = {
    "index.html": "viewer.html",
    "preferences.html": "preferences.html",
    "shared.js": "shared.js",
    "shared.css": "shared.css",
    "controls.js": "controls.js",
    "toml.js": "toml.js",
    "profile-edit.js": "profile-edit.js",
    "whats-new.js": "whats-new.js",
    "whats-new-shots.js": "whats-new-shots.js",
    "releases.html": "releases.html",
    "terms.js": "terms.js",
}
EDITOR = ROOT / "packages" / "server" / "src" / "rtk_server" / "web" / "editor.html"
SHARED_DATA = ("settings.js", "forms.js", "applications.js")  # the same in every home: the fictional user's
SAMPLE_DAYS = (0.4, 0.3, 0.2, 0.1)  # share of a run's cards found on each of the last days, newest first
EXCERPT = 320  # characters of a posting kept on a card
LINE = 160  # characters kept of a quoted line (warnings, blockers)
DATA_RX = re.compile(r"^(?P<head>window\.JOBWATCH = .*?\n)(?P<body>JOBWATCH\[.*?\] = )(?P<json>.*);\n$", re.S)
# first in <head>: the demo's own browser storage, then its pretend file system (both before any page script)
BOOT_TAG = '<script src="demo-boot.js"></script>\n<script src="demo-files.js"></script>\n'
DEMO_TAGS = (
    '<link rel="stylesheet" href="demo.css">\n<script src="demo.js" defer></script>\n'
    '<script src="demo-answers.js" defer></script>\n<script src="demo-prepare.js" defer></script>\n'
    '<script src="demo-next.js" defer></script>\n<script src="demo-welcome.js" defer></script>\n'
)


def excerpt(text, limit=EXCERPT):
    """The start of a text on a word boundary, with a trailing ellipsis when cut."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:.-")
    return cut + "…"


def trim_job(job):
    """One card for the public page: a short excerpt instead of the posting, and no path to a saved one."""
    job = dict(job)
    job["description"] = excerpt(job.get("description")) or None
    job["posting"] = None
    job["forms"] = None
    if job.get("blocker_line"):
        job["blocker_line"] = excerpt(job["blocker_line"], LINE)
    job["warnings"] = [{**w, "line": excerpt(w.get("line"), LINE)} for w in job.get("warnings") or []]
    return job


def from_profile(data, name):
    """A day's data with every card marked with the profile whose run found it (Prepare answers from that profile's
    answers)."""
    return {**data, "jobs": [{**j, "profile": name} for j in data["jobs"]]}


def parse_day(text):
    """(the JS wrapper's parts, the day's data) of a data/<day>.js file."""
    m = DATA_RX.match(text)
    if not m:
        raise ValueError("unexpected data file layout")
    return m, json.loads(m["json"])


def trim_data(data):
    """A day's data with every card trimmed, and nothing about errors or a run in progress."""
    return {**data, "jobs": [trim_job(j) for j in data["jobs"]], "error_jobs": [], "errors": [], "live": None}


def render_day(label, data):
    return (
        "window.JOBWATCH = window.JOBWATCH || {};\n"
        f"JOBWATCH[{json.dumps(label)}] = {json.dumps(data, ensure_ascii=False)};\n"
    )


def trim_day(text):
    """A data/<day>.js file with every card trimmed (the JS wrapper stays as it is)."""
    m, data = parse_day(text)
    return m["head"] + m["body"] + json.dumps(trim_data(data), ensure_ascii=False) + ";\n"


def combine(datas):
    """One day's data from several runs of it: their cards and run records together."""
    return {
        **datas[0],
        "jobs": [j for d in datas for j in d["jobs"]],
        "runs": [r for d in datas for r in d["runs"]],
    }


def posted_counts(data):
    """{posting day: matches + less preferred}, as the results page's calendar counts them."""
    from rtk_outputs.viewer import post_day

    label = data["day"]
    shown = (v for v in data["jobs"] if v.get("status") in ("match", "less"))
    return dict(sorted(Counter(post_day(v, label) for v in shown).items()))


def add_days(day, n):
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


def spread(data, label):
    """{day: data}: one run's cards as if found over the last few days, the newest postings on the
    latest day. Only the found date is made up (the sample days); every card is the run's own."""
    jobs = sorted(data["jobs"], key=lambda j: j.get("posted_at") or "", reverse=True)
    out, start, total = {}, 0, 0.0
    for i, share in enumerate(SAMPLE_DAYS):
        total += share
        end = round(len(jobs) * total) if i < len(SAMPLE_DAYS) - 1 else len(jobs)
        day, bucket = add_days(label, -i), jobs[start:end]
        start = end
        if not bucket:
            continue
        cards = [{**j, "found_at": f"{day}T09:{10 + k % 45:02d}:00", "is_new": i == 0} for k, j in enumerate(bucket)]
        rec = {**(data["runs"][0] if data["runs"] else {}), "at": "09:00", "new": len(cards), "status": "done"}
        out[day] = {**data, "day": day, "jobs": cards, "runs": [rec]}
    return out


def persona():
    """The fictional user's base resume and story bank, for the demo's resume and cover letter."""
    from rtk_documents import parse_resume

    r = parse_resume((EXAMPLE_HOME / "base" / "Resume_Base.txt").read_text())
    skills = []
    for line in r.skills:
        category, _, items = line.lstrip("➢ ").partition(":")
        skills.append({"category": category.strip(), "items": [i.strip() for i in items.split("|")]})
    bank = (EXAMPLE_HOME / "reference" / "cover-letter-template.md").read_text().split("## Bullet bank", 1)[1]
    stories = [re.sub(r"\s+", " ", s).strip() for s in re.split(r"\n- ", "\n" + bank.split("\n", 2)[2])[1:]]
    return {
        "name": r.name,
        "role": r.role,
        "contact": r.contact,
        "summary": " ".join(r.summary),
        "roles": [{"head": x.head, "dates": x.dates, "bullets": x.bullets} for x in r.roles],
        "skills": skills,
        "education": r.education,
        "stories": stories,
    }


# Answers that replace the shared "why this company" answer for jobs from one profile (made up, like the sample user).
PROFILE_ANSWERS = {
    "product": """# Answers for the product profile

SAMPLE for a fictional user. These replace the shared answers when a job comes from this profile.

## Template: "Why do you want to work at <Company>?"
Status: approved
Seen as: "Why do you want to work at <Company>?" / "Why <Company>?"
Length: 100-130 words, two paragraphs

<Company> <one public fact about the company's product, in its own words>. <One sentence on why that matters to the people who use it.> What excites me about this role is the chance to shape the part of the product people touch every day.

At Acme Analytics I led the rebuild of our customer reporting app in React and TypeScript, cutting load time from 6 seconds to under 2 for 400 retail customers, and I built a shared component library three product teams adopted. I'd bring the same care for the details people notice to <the posting's core challenge, restated>.
""",
    "fintech": """# Answers for the fintech profile

SAMPLE for a fictional user. These replace the shared answers when a job comes from this profile.

## Template: "Why do you want to work at <Company>?"
Status: draft
Seen as: "Why do you want to work at <Company>?" / "Why <Company>?"
Length: 100-130 words, two paragraphs

<Company> <one public fact about the company, in its own words>. <One sentence on why money moving correctly matters to the people who rely on it.> What excites me about this role is <the posting's core challenge, in its words>.

I care most about systems people can trust. At Acme Analytics I own our export service from design through on-call, bringing failed exports from 3% to under 0.5%, and I replaced nightly batch imports with an event-driven pipeline so data lands within minutes. I'd bring that care for reliability to <the posting's core challenge, restated>.
""",
}
# questions that still need an answer once, added to the sample's queue so the demo has a few to answer
# The sample lists five questions still to answer once. In the demo most of them are already answered (the answer bank
# has them), so a visitor sees a handful waiting, not a wall: these stay in the queue, the rest become answers.
WAITING = ("Reason for looking", "Failure / mistake")
EXTRA_QUEUE = (  # more waiting questions, added after the sample's rows
    '| Proudest project | "Tell us about a project you are proud of." | One real project and what it changed |',
    '| Other offers | "Do you have other offers?" | Whether to say, and how |',
)
ANSWERED = {  # question type -> (the wording it is seen as, the answer): already in the bank
    "Travel": ('"Are you able to travel up to N%?"', "Up to 25%"),
    "On-call": (
        '"Are you comfortable participating in an on-call rotation?"',
        "Yes. I have carried the pager for my team's services and I'm comfortable with a rotation.",
    ),
    "Security clearance": (
        '"Do you hold an active clearance?"',
        "No active clearance. Willing to start the process if a role needs one.",
    ),
    "Start date": ('"When can you start?" / "Earliest start date"', "Two weeks after an offer, for notice."),
    "Relocation": ('"Are you willing to relocate?"', "No. Remote, or a commute from where I am now."),
}


def queue_text(text):
    """The sample's open-questions table: the questions that are answered in the demo leave it, a couple more join it."""
    lines = text.rstrip("\n").split("\n")
    keep = [ln for ln in lines if not (ln.startswith("|") and ln.split("|")[1].strip() in ANSWERED)]
    last = max(i for i, ln in enumerate(keep) if ln.startswith("|"))
    return "\n".join(keep[: last + 1] + list(EXTRA_QUEUE) + keep[last + 1 :]) + "\n"


def with_answers(facts):
    """facts.md with the demo's already-answered questions added, in the file's own entry format."""
    entries = "".join(
        f"\n## {kind}\nStatus: approved\nSeen as: {wording}\nAnswer: {answer}\n"
        for kind, (wording, answer) in ANSWERED.items()
    )
    return facts.rstrip("\n") + "\n" + entries


def seeded_answer_file(path):
    """An answer file as the demo's disk holds it: the queue shortened, the facts with the answered questions in."""
    text = path.read_text()
    return (
        queue_text(text)
        if path.name == "open-questions.md"
        else with_answers(text)
        if path.name == "facts.md"
        else text
    )


def vfs_files():
    """The made-up home folder the demo's Files page connects to: the demo settings, and the sample user's application
    log, company ratings, answer bank, skills and base documents (the files the pages read and write)."""
    reference = EXAMPLE_HOME / "reference"
    return {
        "toolkit.toml": (DEMO / "toolkit.toml").read_text(),
        "reference/applications.csv": (reference / "applications.csv").read_text(),
        "reference/company-ratings.csv": (reference / "company-ratings.csv").read_text(),
        "reference/confirmed-skills.md": (reference / "confirmed-skills.md").read_text(),
        "reference/applicant-profile.toml": (reference / "applicant-profile.toml").read_text(),
        "base/Resume_Base.txt": (EXAMPLE_HOME / "base" / "Resume_Base.txt").read_text(),
        "base/CoverLetter_Base.txt": (EXAMPLE_HOME / "base" / "CoverLetter_Base.txt").read_text(),
        **{f"reference/answers/profiles/{name}.md": text for name, text in PROFILE_ANSWERS.items()},
        **{
            f"reference/answers/{path.name}": seeded_answer_file(path)
            for path in sorted((reference / "answers").glob("*.md"))
        },
    }


def boot_script(anchor):
    """demo-boot.js with the day the data was built, so the page can move every date forward to today."""
    text = (DEMO / "demo-boot.js").read_text()
    marker = 'var ANCHOR = "";'
    if marker not in text:
        raise ValueError("demo-boot.js has no ANCHOR to fill in")
    return text.replace(marker, f'var ANCHOR = "{anchor}";', 1)


def inject(html):
    """The demo's files: the storage boot script first in <head>, the banner's just before </body>."""
    if DEMO_TAGS in html:
        return html
    html = html.replace("<head>", "<head>\n" + BOOT_TAG, 1)
    i = html.rindex("</body>")
    return html[:i] + DEMO_TAGS + html[i:]


def add_storybook(site, built):
    """Copy a built Storybook into the site and tell the pages it is there (demo.js then links to it)."""
    if not (built / "index.html").is_file():
        raise SiteProblem([f"no built Storybook in {built} (npm run build in storybook/)"])
    shutil.copytree(built, site / "storybook")
    tag = '<meta name="demo-storybook" content="storybook/index.html">\n'
    for page in site.glob("*.html"):
        page.write_text(page.read_text().replace("</head>", tag + "</head>", 1))


def make_home(home):
    """A throwaway home: the fictional user, with the demo config on top."""
    shutil.copytree(EXAMPLE_HOME, home, dirs_exist_ok=True)
    shutil.copy(DEMO / "toolkit.toml", home / "toolkit.toml")


def sample_salary(job):
    """A made-up pay range for a posting that lists none, or "" to leave it unlisted (about a quarter
    stay unlisted, so the page still shows the neutral case). Stable per job: the same id always gets
    the same range, from its level. Labeled "(sample)" on the card."""
    seed = int(hashlib.sha256(str(job.get("id", "")).encode()).hexdigest(), 16)
    if seed % 100 >= 74:
        return ""
    title = f"{job.get('level', '')} {job.get('title', '')}".lower()
    base = (
        240
        if re.search(r"principal|distinguished|director", title)
        else 205
        if "staff" in title
        else 165
        if "senior" in title
        else 130
    )
    low = round((base + seed // 100 % 25 - 12) / 5) * 5
    return f"${low}K-${low + 25 + seed // 7 % 4 * 5}K (sample)"


def add_sample_salaries(home):
    """Give the saved results' unlisted salaries a sample range; returns how many were added.
    The saved state is what `jobwatch --rebuild` re-scores, so the scores stay the engine's own."""
    added = 0
    for state_file in sorted((home / "jobs").glob("????-??-??.json")):
        state = json.loads(state_file.read_text())
        for group in ("matches", "rejected", "non_us"):
            for job in state.get(group, {}).values():
                if not job.get("salary"):
                    salary = sample_salary(job)
                    if salary:
                        job["salary"] = salary
                        added += 1
        state_file.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    return added


def rescore(home, name):
    """Re-score the saved results with the current demo config and the sample salaries: no requests."""
    shutil.copy(DEMO / "toolkit.toml", home / "toolkit.toml")
    add_sample_salaries(home)
    env = {**os.environ, "RESUME_TOOLKIT_HOME": str(home)}
    cmd = ["uv", "run", "--quiet", "jobwatch", "--profile", name, "--rebuild", "--no-open"]
    return subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.DEVNULL).returncode == 0


def run_profile(home, name, max_jobs):
    """Run jobwatch for one profile in its own home; True when it ended without an error exit."""
    env = {**os.environ, "RESUME_TOOLKIT_HOME": str(home)}
    cmd = ["uv", "run", "--quiet", "jobwatch", "--profile", name, "--no-open", "--max-jobs", str(max_jobs)]
    print(f"demo: {' '.join(cmd[3:])}", file=sys.stderr)
    return subprocess.run(cmd, cwd=ROOT, env=env).returncode == 0


def latest_day(home):
    """(day, data) of the newest data/<day>.js in a home, or None."""
    days = sorted((home / "jobs" / "data").glob("????-??-??.js"))
    if not days:
        return None
    _, data = parse_day(days[-1].read_text())
    return days[-1].stem, data


def runs_script(per, combined):
    """data/runs.js: every run type's own results on every sample day, for the page to switch between
    and replay as a simulated run. `per` is {profile: {day: data}}, `combined` {day: data}."""
    runs = {name: {"label": RUNS[name][0], "blurb": RUNS[name][1], "days": days} for name, days in per.items()}
    runs[ALL[0]] = {"label": ALL[1], "blurb": ALL[2], "days": combined}
    body = {"order": [ALL[0], *per], "runs": runs}
    return f"window.DEMO_RUNS = {json.dumps(body, ensure_ascii=False)};\n"


REQUIRED = (
    "index.html",
    "preferences.html",
    "shared.js",
    "shared.css",
    "terms.js",
    "demo-boot.js",
    "demo-files.js",
    "demo.js",
    "demo-prepare.js",
    "demo-preview.js",
    "demo-answers.js",
    "demo-answers-page.js",
    "demo-next.js",
    "demo-settings-page.js",
    "demo-welcome.js",
    "demo-editor.js",
    "editor.html",
    "engineering.html",
    "answers.html",
    "settings.html",
    "demo.css",
    ".nojekyll",
    "data/runs.js",
    "data/persona.js",
    "data/vfs.js",
    "data/rules.js",
    "data/postings.js",
    "controls.js",
    "toml.js",
    "profile-edit.js",
    "whats-new.js",
    "whats-new-shots.js",
    "releases.html",
    "preview-click.js",
    "data/index.js",
    "data/settings.js",
    "data/applications.js",
)
NOT_PUBLISHED = ("/Users/", "/home/", "/private/", "rtk-demo-homes", "demo-homes", "RESUME_TOOLKIT_HOME")


def verify_site(root, min_cards=10):
    """What is wrong with a built site (an empty list: fine to publish)."""
    root = Path(root)
    problems = [
        f"missing {name}"
        for name in REQUIRED
        if not (root / name).is_file() or not (root / name).stat().st_size and name != ".nojekyll"
    ]
    if problems:
        return problems
    index = (root / "index.html").read_text()
    if (
        not 0 <= index.find("demo-boot.js") < index.find("demo-files.js") < index.find('<script src="shared.js"')
        and "shared.js" in index
    ):
        problems.append("the demo scripts do not come first in index.html")
    days = sorted((root / "data").glob("????-??-??.js"))
    if not days:
        return problems + ["no day data"]
    cards = 0
    for day in days:
        try:
            _, data = parse_day(day.read_text())
        except ValueError:
            problems.append(f"{day.name} is not a data file")
            continue
        cards += len(data["jobs"])
        long = [j["id"] for j in data["jobs"] if len(j.get("description") or "") > EXCERPT + 1]
        if long:
            problems.append(f"{day.name} has {len(long)} descriptions longer than {EXCERPT} characters")
        if any(j.get("posting") for j in data["jobs"]):
            problems.append(f"{day.name} points at saved postings")
    if cards < min_cards:
        problems.append(f"only {cards} cards (expected at least {min_cards})")
    for path in root.rglob("*"):
        if path.is_file() and path.suffix in {".js", ".html", ".css", ".json"}:
            text = path.read_text(errors="ignore")
            leaked = [s for s in NOT_PUBLISHED if s in text]
            if leaked:
                problems.append(f"{path.relative_to(root)} contains {leaked[0]!r}")
    return problems


class SiteProblem(Exception):
    """The built site failed verify_site."""


def demo_rules():
    """The default plugin's profiles and the fields the editor shows for them, for demo-editor.js."""
    import rtk_format_classic
    from rtk_core.api import Context
    from rtk_core.paths import Paths
    from rtk_documents import rules

    with tempfile.TemporaryDirectory() as home:  # an empty home: nobody's own rules get in
        ctx = Context(Paths(home=Path(home), repo=ROOT))
        found, _ = rules.catalog(ctx)
        layouts = {
            k: [x for x in rules.layouts(ctx, k) if x["id"].startswith("default/")] for k in ("resume", "letter")
        }
    fields = {
        kind: [
            {"table": table, "key": key, "type": list(t) if isinstance(t, tuple) else t, "label": label}
            for table, specs in (("rules", rules.specs(kind)), ("design", rules.design_specs(kind)))
            for key, (t, label) in specs.items()
        ]
        for kind in ("resume", "letter")
    }
    # the classic format's pages, without their scripts: the demo draws on the real stylesheet
    pages = Path(rtk_format_classic.__file__).parent
    templates = {
        kind: re.sub(r"(?s)<script.*?</script>\s*|<!--.*?-->\s*", "", (pages / f"{kind}.html").read_text())
        for kind in ("resume", "letter")
    }
    return {
        "profiles": [p for p in found.values() if p["source"] == "default"],
        "fields": fields,
        "templates": templates,
        "layouts": layouts,
    }


def posting_skills(homes, found, limit=60):
    """data/postings.js: the skills each listed job names, read from its full posting at build time. Only the
    names are published, never the text. Jobs with fewer than three are left out."""
    from rtk_core.util import SKILL_SPELLING
    from rtk_server import coverage

    known = {k.lower(): k for k in coverage.ALIASES.values()}
    spellings = {}
    for other, usual in [*SKILL_SPELLING.items(), *coverage.ALIASES.items()]:
        spellings.setdefault(known.get(usual.lower(), usual), set()).add(other)
    out, seen = [], set()
    for name, (_, data) in found.items():
        for job in data["jobs"]:
            if job["id"] in seen:
                continue
            seen.add(job["id"])
            saved = homes[name] / "jobs" / job["posting"] if job.get("posting") else None
            text = saved.read_text() if saved and saved.is_file() else job.get("description") or ""
            named, _ = coverage.compare(text, text, job.get("skills") or [], job["company"])
            if len(named) >= 3:
                skills = [[n, sorted({n, *(spellings.get(n, ()) if len(n) > 3 else ())})] for n in named]
                out.append({"id": job["id"], "title": job["title"], "company": job["company"], "skills": skills})
    out.sort(key=lambda p: (p["company"].lower(), p["title"].lower()))
    return out[:limit]


def editor_page():
    """The server's document editor, with demo-editor.js standing in for the server."""
    tag = '<script src="shared.js"></script>'
    html = EDITOR.read_text()
    if tag not in html:
        raise ValueError("editor.html has no shared.js tag")
    return html.replace(
        tag,
        tag
        + '\n<script src="data/vfs.js"></script>\n<script src="data/rules.js"></script>\n<script src="data/postings.js"></script>\n<script src="controls.js"></script>\n<script src="demo-preview.js"></script>\n<script src="demo-editor.js"></script>',
        1,
    )


def publish(homes, out, min_cards=1, storybook=None):
    """Write the site into `out` from {profile: home} (a profile whose run produced nothing is
    skipped); returns the number of cards, 0 when nothing ran (the old `out` stays)."""
    found = {name: latest_day(home) for name, home in homes.items()}
    found = {name: got for name, got in found.items() if got}
    if not found:
        return 0
    jobs_dir = homes[next(iter(found))] / "jobs"
    label = max(day for day, _ in found.values())
    per = {name: spread(from_profile(trim_data(data), name), label) for name, (_, data) in found.items()}
    days = sorted({d for sample in per.values() for d in sample})
    combined = {d: combine([sample[d] for sample in per.values() if d in sample]) for d in days}
    staging = Path(tempfile.mkdtemp(prefix="demo-site-", dir=out.parent))
    try:
        (staging / "data").mkdir()
        for name, template in PAGES.items():
            text = (OUTPUTS / template).read_text()
            (staging / name).write_text(inject(text) if name.endswith(".html") else text)
        for day in days:
            (staging / "data" / f"{day}.js").write_text(render_day(day, combined[day]))
        (staging / "data" / "runs.js").write_text(runs_script(per, combined))
        (staging / "data" / "vfs.js").write_text(f"window.DEMO_VFS = {json.dumps(vfs_files(), ensure_ascii=False)};\n")
        (staging / "data" / "rules.js").write_text(
            f"window.DEMO_RULES = {json.dumps(demo_rules(), ensure_ascii=False)};\n"
        )
        (staging / "data" / "postings.js").write_text(
            f"window.DEMO_POSTINGS = {json.dumps(posting_skills(homes, found), ensure_ascii=False)};\n"
        )
        (staging / "data" / "persona.js").write_text(
            f"window.DEMO_PERSONA = {json.dumps(persona(), ensure_ascii=False)};\n"
        )
        posted = {day: posted_counts(combined[day]) for day in days}
        (staging / "data" / "dates.json").write_text(json.dumps(posted, indent=1, sort_keys=True) + "\n")
        (staging / "data" / "index.js").write_text(
            "window.JOBWATCH = window.JOBWATCH || {};\n"
            f"JOBWATCH.days = {json.dumps(days)};\nJOBWATCH.posted = {json.dumps(posted, sort_keys=True)};\n"
        )
        for name in SHARED_DATA:
            if (jobs_dir / "data" / name).exists():
                (staging / "data" / name).write_text((jobs_dir / "data" / name).read_text())
        for name in (
            "demo.js",
            "demo-prepare.js",
            "demo-answers.js",
            "demo-answers-page.js",
            "demo-next.js",
            "demo-settings-page.js",
            "demo-welcome.js",
            "demo-editor.js",
            "demo-preview.js",
            "demo-files.js",
            "demo.css",
        ):
            shutil.copy(DEMO / name, staging / name)
        shutil.copy(EDITOR.parent / "preview-click.js", staging / "preview-click.js")
        (staging / "answers.html").write_text(inject((DEMO / "answers.html").read_text()))
        (staging / "settings.html").write_text(inject((DEMO / "settings.html").read_text()))
        (staging / "engineering.html").write_text(inject((DEMO / "engineering.html").read_text()))
        (staging / "editor.html").write_text(inject(editor_page()))
        (staging / "demo-boot.js").write_text(boot_script(label))
        if storybook:
            add_storybook(staging, Path(storybook))
        (staging / ".nojekyll").write_text("")
        problems = verify_site(staging, min_cards=min_cards)
        if problems:
            raise SiteProblem(problems)
        if out.exists():
            shutil.rmtree(out)
        staging.rename(out)  # swapped in only when complete
        return sum(len(d["jobs"]) for d in combined.values())
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?", default=str(ROOT / "demo-site"), help="output folder (default: demo-site/)")
    ap.add_argument("--max-jobs", type=int, default=15, help="new jobs opened per profile run (default 15)")
    ap.add_argument(
        "--reuse",
        action="store_true",
        help="skip the runs: re-score the results saved in demo-homes/ with the current config and rebuild",
    )
    ap.add_argument("--min-cards", type=int, default=10, help="fail if the site has fewer cards than this (default 10)")
    ap.add_argument("--verify", metavar="DIR", help="only check an already built site and exit (0 fine, 3 problems)")
    ap.add_argument(
        "--storybook", metavar="DIR", help="a built Storybook to publish with the site, linked from its footer"
    )
    ap.add_argument("--homes", metavar="DIR", help="where the profiles' homes are kept (default: demo-homes/)")
    args = ap.parse_args(argv)
    if args.verify:
        problems = verify_site(args.verify, min_cards=args.min_cards)
        print("\n".join(problems) if problems else f"demo: {args.verify} is fine to publish")
        return 3 if problems else 0
    out = Path(args.out).resolve()
    root = Path(args.homes).resolve() if args.homes else HOMES
    if args.reuse:
        homes = {name: root / name for name in PROFILES if (root / name).is_dir()}
        if not homes:
            print(f"demo: no saved results in {root}; run without --reuse first", file=sys.stderr)
            return 2
        for name, home in homes.items():
            if not rescore(home, name):
                print(f"demo: could not re-score {name}", file=sys.stderr)
    else:
        homes = {}
        for name in PROFILES:
            home = root / name
            if home.exists():
                shutil.rmtree(home)  # a fresh run: old results would count as already seen
            make_home(home)
            homes[name] = home
            if not run_profile(home, name, args.max_jobs):
                print(f"demo: profile {name} failed; continuing with the others", file=sys.stderr)
            elif not rescore(home, name):
                print(f"demo: could not re-score {name}", file=sys.stderr)
    try:
        cards = publish(homes, out, min_cards=args.min_cards, storybook=args.storybook)
    except SiteProblem as e:
        print("demo: the built site failed its checks; the old site stays:", *e.args[0], sep="\n  ", file=sys.stderr)
        return 3
    if not cards:
        print("demo: nothing to show (no board answered); the old site stays", file=sys.stderr)
        return 2
    print(f"demo: {cards} cards written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
