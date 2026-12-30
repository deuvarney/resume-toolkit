"""Read a job's posting and application form from the company's hiring platform.

Two modes. Neither sends any request to a job listing site.

  fetch <url>    One job you picked. Saves posting + form to <home>/jobs/applications/<slug>/,
                 runs the location check on the company's own text, and maps every
                 question to the answer bank (<home>/reference/answers/).
                   uv run ats fetch https://jobs.ashbyhq.com/nerdwallet/<uuid>
                   uv run ats fetch https://job-boards.greenhouse.io/samsara/jobs/8024110
                   uv run ats fetch https://jobs.lever.co/palantir/<uuid>
                   uv run ats fetch "https://www.samsara.com/...?gh_jid=8024110" --board samsara

  harvest        One-off pass to grow the answer bank. Takes companies from past
                 watcher matches (<home>/jobs/*.json, local), finds their public job board,
                 reads a few engineering forms each, and writes the question catalog
                 <home>/reference/answers/question-catalog.md (raw forms in <home>/jobs/ats/forms/).
                   uv run ats harvest --companies 60 --per-company 2
                   uv run ats harvest --names "NerdWallet,Samsara,Twilio"

Sources and pacing: see rtk_ats. Only the public ATS feeds are contacted.
"""

import argparse
import datetime as dt
import glob
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from rtk_ats import LISTERS, AtsError, Budget, Http, find_board, get_job, lever_job, parse_url
from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_core.util import help_formatter
from rtk_eligibility.rules import check as check_location
from rtk_eligibility.rules import load_profile

PATHS = Paths()
ATS_DIR = PATHS.jobs / "ats"
CACHE = ATS_DIR / "cache"
FORMS = ATS_DIR / "forms"
APPS = PATHS.jobs / "applications"
CATALOG = PATHS.reference / "answers" / "question-catalog.md"


def config():
    return Config.load(PATHS.config) if PATHS.config.exists() else None


def profile():
    """Your applicant profile (for the location check), or None."""
    cfg = config()
    rel = (cfg.plugin_settings("eligibility") if cfg else {}).get("profile", "reference/applicant-profile.toml")
    path = PATHS.resolve(rel)
    return load_profile(path) if path.exists() else None


def title_check():
    """Your title rules ([plugins.title])."""
    from rtk_checks import Title

    cfg = config()
    return Title(None, cfg.plugin_settings("title") if cfg else {})


# -------------------------------------------------------------- question mapping
# (category, bank file or None, pattern). First match wins; order matters.
CATEGORIES = [
    (
        "Follow-up (if yes / if other)",
        None,
        r"(?i)^\W*if (?:yes|no|other|so|you (?:selected|answered|chose))\b|please (?:specify|explain) (?:if|below)",
    ),
    (
        "Demographic / EEO (you answer)",
        None,
        r"(?i)gender|race|ethnic|hispanic|latino|veteran|disabilit|sexual orientation|transgender|pronoun|age range|lgbt|equal (?:employment )?opportunity|voluntary self",
    ),
    ("Sponsorship", "facts.md", r"(?i)sponsor|visa|immigration|h-?1b"),
    (
        "Work authorization",
        "facts.md",
        r"(?i)authori[sz]ed to work|legally (?:authori|eligible|able) to work|right to work|work permit|eligible to work",
    ),
    (
        "Citizenship / clearance",
        "open-questions.md",
        r"(?i)citizen|clearance|polygraph|export (?:control|compliance)|u\.s\. person|itar|permanent resident|government official",
    ),
    (
        "Location / residence",
        "facts.md",
        r"(?i)zip|postal|reside|residence|located|location|\blive in\b|which state|city|country|address|time ?zone",
    ),
    (
        "Relocation / on-site",
        "open-questions.md",
        r"(?i)relocat|on-?site|in[- ]office|hybrid|commut|days (?:a|per) week|in-person|travel",
    ),
    (
        "Pay expectations",
        "open-questions.md",
        r"(?i)salary|compensation|pay expectation|desired pay|(?:hourly|pay) rate|salary range|^\W*currency\b",
    ),
    (
        "Start date / notice",
        "open-questions.md",
        r"(?i)start date|notice period|when (?:can|could|would) you (?:start|begin)|availability to start|earliest",
    ),
    (
        "Non-compete / agreements",
        "open-questions.md",
        r"(?i)non-?compet|non-?solicit|restrictive covenant|agreement which would|bound by",
    ),
    (
        "Previously worked here / referral",
        "facts.md",
        r"(?i)previously (?:worked|employed|applied|been employed)|have you been employed by|existing employee|contract work for|ever worked|ever been (?:an )?(?:employee|employed|contractor|credentialed)|employed by or engaged|immediate (?:or close )?family|worked (?:at|for) .* before|former employee|\breferr|know anyone|relatives?|related to",
    ),
    (
        "How did you hear",
        "open-questions.md",
        r"(?i)how (?:did )?you (?:first )?(?:hear|find|learn)|where did you (?:hear|find|learn)|learned about|source",
    ),
    (
        "AI use policy / consent",
        None,
        r"(?i)ai agent applying|on behalf of a candidate|may use ai|ai (?:responsible )?use policy|responsible use|ai (?:policy|notetaker|interview|tool use|transcription)|artificial intelligence.*(?:interview|policy)|record(?:ing|ed)|transcri",
    ),
    (
        "Privacy / consent / attestation (you answer)",
        None,
        r"(?i)privacy|personal data|consent|acknowledge|certify|attest|agree|gdpr|background check|drug",
    ),
    (
        "Why this company",
        "why-company.md",
        r"(?i)why (?:do you want to|are you interested|.*interest)|why .* (?:join|work (?:at|for|with))|what (?:interests|excites|draws|attracts) you|why us|motivat|^\W*why [A-Z]|what made you (?:decide|want) to apply|why you're applying|purpose means to you",
    ),
    (
        "AI-assisted development",
        "ai-development.md",
        r"(?i)\bai\b|llm|machine learning|copilot|claude|cursor|agent|genai|generative",
    ),
    (
        "Technical challenge",
        "technical-challenge.md",
        r"(?i)challeng|difficult|hard(?:est)? (?:problem|bug)|debug|technical problem|complex problem|incident",
    ),
    (
        "Proudest work / impact",
        "proudest-work.md",
        r"(?i)proud|accomplish|achievement|impact|favorite project|project you|built|describe a project|example of your work|portfolio piece",
    ),
    ("Leadership / mentoring", "leadership.md", r"(?i)lead|mentor|influence|ownership|initiative|staff engineer"),
    (
        "Collaboration / conflict",
        "collaboration.md",
        r"(?i)collaborat|cross-functional|disagree|conflict|stakeholder|product manager|designer|feedback",
    ),
    ("Remote work", "remote-work.md", r"(?i)remote|distributed|async"),
    ("Age 18+", "facts.md", r"(?i)18 years|at least 18|over 18|of legal age"),
    (
        "Job preferences (talent networks)",
        "open-questions.md",
        r"(?i)(?:what|which) (?:company stages?|company size|industries|type\(?s?\)? of opportunit|work environment)|preferred work environment|interested in\?$",
    ),
    (
        "Marketing opt-in (you answer)",
        None,
        r"(?i)stay up to date|receive (?:job )?alerts|similar jobs|newsletter|talent community",
    ),
    (
        "Icebreaker / personality",
        None,
        r"(?i)snack|fun fact|hobb|favorite (?:book|food|movie|tool)|superpower|outside of work",
    ),
    (
        "Specialization / role focus",
        "open-questions.md",
        r"(?i)specializ|area of (?:focus|expertise)|primary (?:stack|language|focus)|which (?:team|role|track)",
    ),
    (
        "Experience story (role-specific)",
        "proudest-work.md",
        r"(?i)describe (?:your|a time|an? |the )|tell us about (?:your|a time|an? )|walk us through|give an example|share an example",
    ),
    (
        "Experience / skills check",
        "open-questions.md",
        r"(?i)years of experience|how many years|^\W*(?:total )?years\b|years of hands-on|experience do you have|experience with|proficien|familiar with|have you (?:used|worked with|built)|rate your|level of|do you have experience|are you experienced",
    ),
    (
        "Languages spoken",
        None,
        r"(?i)language skill|languages? (?:do you )?speak|english level|fluent|proficiency in (?:english|spanish)",
    ),
    (
        "Contact / profile fields",
        "facts.md",
        r"(?i)legal (?:first |last |birth )?name|other links|stackexchange|^(?:(?:first|last|full|middle|preferred|legal)\s*(?:&|and)?\s*)*name\b|twitter|\bx\b ?/|handle|college|e-?mail|phone|linkedin|github|website|portfolio|resume|cv|cover letter|current (?:company|employer|title)|most recent (?:company|employer)|school|university|degree|education|pronunciation",
    ),
    (
        "Open-ended / anything else",
        "why-company.md",
        r"(?i)anything (?:else|additional)|additional information|tell us (?:about yourself|more)|share more|other details|if (?:other|yes)",
    ),
]
CAT_RX = [(name, f, re.compile(rx)) for name, f, rx in CATEGORIES]


def categorize(label, section="application"):
    if section == "demographic":
        return "Demographic / EEO (you answer)", None
    for name, f, rx in CAT_RX:
        if rx.search(label):
            return name, f
    return "Uncategorized (new bank category?)", None


def norm(label):
    s = re.sub(r"(?i)\b(?:at|for|to|join)\s+[A-Z][\w&.'-]*(?:\s+[A-Z][\w&.'-]*)*", " <Company>", label)
    s = re.sub(r"\s+", " ", re.sub(r"[*✱?:.]+$", "", s)).strip()
    return s.lower()


# ---------------------------------------------------------------------- outputs
def describe(job, profile):
    elig = (
        check_location(job["lines"], profile, title=job["title"])
        if job["lines"] and profile
        else {"verdict": "unknown", "reason": "no description", "evidence": []}
    )
    L = [
        f"# {job['title']} ({job['board']}, {job['platform']})",
        "",
        job["url"],
        "",
        f"**Location check (company's own text):** {elig['verdict']} — {elig['reason']}",
    ]
    L += [f"> {e}" for e in elig["evidence"]] + [
        "",
        "## Application questions",
        "",
        "| # | Question | Type | Req | Category | Answer from |",
        "|---|---|---|---|---|---|",
    ]
    for n, q in enumerate(job["questions"], 1):
        cat, f = categorize(q["label"], q["section"])
        src = f"`{f}`" if f else ("you" if "you answer" in cat else "—")
        opts = f" ({'; '.join(q['options'][:6])})" if q["options"] else ""
        L.append(
            f"| {n} | {q['label'].replace('|', '/')}{opts.replace('|', '/')} | {q['type']} | {'yes' if q['required'] else ''} | {cat} | {src} |"
        )
    return "\n".join(L) + "\n", elig


def title_key(title):
    return " ".join(re.findall(r"[a-z0-9+#]+", re.sub(r"\(.*?\)", " ", title.lower())))


def board_link(platform, board, job):
    host = {"ashby": "jobs.ashbyhq.com", "lever": "jobs.lever.co"}.get(platform)
    return job.get("url") or (f"https://{host}/{board}/{job['id']}" if host else "")


def place_words(text):
    return set(re.findall(r"[a-z]+", text.lower())) - {"united", "states", "us", "usa", "or"}


def days_apart(one, other):
    try:
        return abs((dt.date.fromisoformat(str(one)[:10]) - dt.date.fromisoformat(str(other)[:10])).days)
    except ValueError:
        return 100_000


def fit(job, wanted, posted):
    """How well a board's posting fits your card: a shared place counts for more than a date within two weeks."""
    return (2 if wanted & place_words(job.get("location", "")) else 0) + (
        1 if days_apart(posted, job.get("updated", "")) <= 14 else 0
    )


def find_posting(http, company, title, location="", posted=""):
    """(platform, board, job or None, close titles, the other postings it was picked from).
    Of several, the best fit by location and posting date is taken. With no posting of exactly this title, a
    close title is taken only if it is the only one, or fits clearly better than the rest."""
    platform, board, jobs = find_board(http, company)
    if not platform:
        return None, None, None, [], []
    want = title_key(title)
    wanted = place_words(location)
    same = [j for j in jobs if title_key(j["title"]) == want]

    def rank(j):  # stable: the board's own order on a tie
        return -fit(j, wanted, posted), days_apart(posted, j.get("updated", ""))

    same.sort(key=rank)
    near = [j for j in jobs if want and (want in title_key(j["title"]) or title_key(j["title"]) in want)]
    near.sort(key=rank)
    clear = len(near) == 1 or (len(near) > 1 and fit(near[0], wanted, posted) > fit(near[1], wanted, posted))
    picks = same or (near if clear else [])
    others = [
        {"title": j["title"], "location": j.get("location", ""), "url": board_link(platform, board, j)}
        for j in (same or (near if picks else []))[1:6]
    ]
    return platform, board, picks[0] if picks else None, [j["title"] for j in near[:5]], others


def cmd_fetch(args):
    http = Http(args.max_requests, CACHE)
    job, why, jid = None, "no link to a job was given", ""
    others = []
    if args.url:
        try:
            platform, board, jid = parse_url(args.url, args.board)
            job = get_job(http, platform, board, jid)
            why = f"{platform}: job {jid} on board '{board}' not found (closed, or wrong --board)."
        except AtsError as e:
            why = str(e)
    if not job and args.company and args.title:
        print(f"Looking for this role on {args.company}'s public job board...")
        try:
            platform, board, found, near, others = find_posting(
                http, args.company, args.title, args.location or "", args.posted or ""
            )
        except Budget as e:
            sys.exit(f"stopped: {e}")
        if not platform:
            sys.exit(f"{why}\nNo public Greenhouse, Ashby or Lever board found for {args.company}.")
        if not found:
            close = "".join(f"\n  {t}" for t in near) or "\n  none"
            sys.exit(f"{why}\n{platform}/{board} has no single posting titled '{args.title}'. Close titles:{close}")
        jid = found["id"]
        job = (
            lever_job(http, board, jid, found.get("_desc"))
            if platform == "lever"
            else get_job(http, platform, board, jid)
        )
        print(f"Found on {platform}/{board}. Check that it is the same company and role before using it.")
        if others:
            print(f"Best match by location and date. {len(others)} other posting(s) it could be:")
            print("".join(f"  {o['location']}  {o['url']}\n" for o in others), end="")
    if not job:
        sys.exit(why)
    out = APPS / f"{board}_{jid[:8]}"
    out.mkdir(parents=True, exist_ok=True)
    if others:
        job["others"] = others
    md, elig = describe(job, profile())
    (out / "form.json").write_text(json.dumps(job, indent=1))
    (out / "posting.md").write_text(
        f"# {job['title']} ({board})\n\n{job['url']}\nSaved {dt.date.today()}\n\n---\n\n"
        + "\n".join(job["lines"])
        + "\n"
    )
    (out / "questions.md").write_text(md)
    print(md)
    print(f"saved to {PATHS.shown(out)}/ ({http.sent} requests)")


def watch_companies():
    c: Counter[str] = Counter()
    for f in glob.glob(str(PATHS.jobs / "20*.json")):
        for j in json.loads(Path(f).read_text()).get("matches", {}).values():
            c[j["company"]] += 1
    return [name for name, _ in c.most_common()]


US_OR_REMOTE = re.compile(r"(?i)remote|united states|\bUSA?\b|\b[A-Z]{2}\b|anywhere")


def cmd_harvest(args):
    title = title_check()
    http = Http(args.max_requests, CACHE)
    FORMS.mkdir(parents=True, exist_ok=True)
    boards_file = ATS_DIR / "boards.json"
    boards = json.loads(boards_file.read_text()) if boards_file.exists() else {}
    names = [n.strip() for n in args.names.split(",")] if args.names else watch_companies()[: args.companies]
    try:
        for company in names:
            if company in boards and boards[company] is None:
                continue  # probed before, no public board
            if company in boards:
                platform, slug = boards[company]
                jobs = LISTERS[platform](http, slug)
            else:
                platform, slug, jobs = find_board(http, company)
                boards[company] = [platform, slug] if platform else None
                boards_file.write_text(json.dumps(boards, indent=1))
            if not jobs:
                print(f"  -  {company}: no public Greenhouse/Ashby/Lever board")
                continue
            picks = [j for j in jobs if title.ok(j["title"]) and US_OR_REMOTE.search(j["location"] or "remote")]
            picks = sorted(picks, key=lambda j: "remote" not in (j["location"] or "").lower())[: args.per_company]
            got = 0
            for j in picks:
                path = FORMS / f"{platform}_{slug}_{j['id'][:12]}.json"
                if path.exists():
                    got += 1
                    continue
                job = (
                    lever_job(http, slug, j["id"], j.get("_desc"))
                    if platform == "lever"
                    else get_job(http, platform, slug, j["id"])
                )
                if job:
                    job["company"] = company
                    path.write_text(json.dumps(job, indent=1))
                    got += 1
            print(f"  +  {company}: {platform}/{slug}, {len(jobs)} jobs, {got} forms")
    except Budget as e:
        print(f"stopped: {e}")
    write_catalog()
    print(f"{http.sent} requests sent; catalog: {PATHS.shown(CATALOG)}")


def write_catalog():
    forms = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(FORMS / "*.json")))]
    seen: defaultdict[tuple, dict[str, Any]] = defaultdict(
        lambda: {
            "count": 0,
            "companies": set(),
            "labels": Counter(),
            "types": Counter(),
            "req": 0,
            "options": Counter(),
        }
    )
    for job in forms:
        for q in job["questions"]:
            cat, f = categorize(q["label"], q["section"])
            if cat == "Contact / profile fields":
                continue
            k = (cat, f, norm(q["label"]))
            s = seen[k]
            s["count"] += 1
            s["companies"].add(job.get("company") or job["board"])
            s["labels"][q["label"]] += 1
            s["types"][q["type"]] += 1
            s["req"] += q["required"]
            s["options"].update(q["options"][:8])
    by_cat: defaultdict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for (cat, f, _), s in seen.items():
        by_cat[(cat, f)].append(s)
    companies = {job.get("company") or job["board"] for job in forms}
    L = [
        "# Application question catalog",
        "",
        f"Generated {dt.date.today()} by `uv run ats harvest` from {len(forms)} application forms at "
        f"{len(companies)} companies (Greenhouse, Ashby, Lever). Contact fields (name, email, resume, "
        "LinkedIn...) are left out. Regenerated on every harvest; don't edit by hand.",
        "",
        "Use it to decide which answer-bank entries to write next: categories near the top come up most.",
        "",
        "| Category | Bank file | Forms asking | Distinct wordings |",
        "|---|---|---|---|",
    ]
    order = sorted(by_cat.items(), key=lambda kv: -sum(s["count"] for s in kv[1]))
    for (cat, f), items in order:
        L.append(f"| {cat} | {('`' + f + '`') if f else '—'} | {sum(s['count'] for s in items)} | {len(items)} |")
    for (cat, f), items in order:
        L += ["", f"## {cat}" + (f" → `{f}`" if f else ""), ""]
        for s in sorted(items, key=lambda s: -s["count"])[:25]:
            label = s["labels"].most_common(1)[0][0]
            typ = s["types"].most_common(1)[0][0]
            opts = [o for o, _ in s["options"].most_common(6)]
            L.append(
                f"- **{s['count']}×** {label}  \n  _{typ}{', usually required' if s['req'] * 2 >= s['count'] else ''}"
                f"{'; options: ' + ' / '.join(opts) if opts else ''}; e.g. {', '.join(sorted(s['companies'])[:4])}_"
            )
        if len(items) > 25:
            L.append(f"- …and {len(items) - 25} rarer wordings")
    CATALOG.write_text("\n".join(L) + "\n")


def main(argv=None):
    """Read a job's posting and application form from its hiring platform and map the questions to your answer bank."""
    ap = argparse.ArgumentParser(prog="ats", description=__doc__, formatter_class=help_formatter())
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="one job you picked")
    f.add_argument("url", nargs="?")
    f.add_argument("--company", help="with --title: look on the company's public board if the link doesn't work")
    f.add_argument("--title")
    f.add_argument("--location", help="with --title: of several postings with that title, take the closest to this")
    f.add_argument("--posted", help="with --title: then the one posted closest to this date (YYYY-MM-DD)")
    f.add_argument("--board", help="Greenhouse board name, for company-site links with ?gh_jid=")
    f.add_argument("--max-requests", type=int, default=10)
    h = sub.add_parser("harvest", help="build the question catalog")
    h.add_argument("--companies", type=int, default=60, help="top N companies from past watcher matches")
    h.add_argument("--names", help="comma-separated company names instead")
    h.add_argument("--per-company", type=int, default=2)
    h.add_argument("--max-requests", type=int, default=400)
    sub.add_parser("catalog", help="rebuild question-catalog.md from saved forms (no requests)")
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        cmd_fetch(args)
    elif args.cmd == "harvest":
        cmd_harvest(args)
    else:
        write_catalog()


if __name__ == "__main__":
    sys.exit(main())
