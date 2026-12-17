"""Can you be hired from one of your home states? Read from the job description.

Home states come from the applicant profile (user/reference/applicant-profile.toml,
private). The plugin wrapper is in __init__.py; the command line in cli.py:

    uv run eligibility user/jobs/postings/*.md
    uv run eligibility --only excluded,limited user/jobs/postings/*.md

Verdicts (most to least serious):
  excluded  the posting names where it hires, and none of the home states qualify
  limited   some home states are ruled out, others are fine
  warn      a location condition worth a look: a soft "based in" one state ("ideally
            based in", "this role is based in"), an office or commute rule in the
            commute area, hybrid days the posting doesn't require. Never rejects.
            A *required* home elsewhere ("must be based in Texas", "must reside in")
            is a hiring list of one and rejects (set willing_to_relocate in the profile).
  ok        a hiring list names a home state
  none      no state limits found (most postings)

How it reads a posting: sentences that talk about hiring/living/being based somewhere
are kept; pay-transparency, conviction-record and benefits notices are skipped (they
list states for legal reasons, not hiring ones). Each state named in a kept sentence
counts as allowed or denied by the closest marker before it ("approved to hire in" vs
"except", "outside of", "not hiring in"). Parentheses that name no state are dropped
first, so "California (excluding San Francisco), Colorado" keeps Colorado allowed.
"""

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

STATES = {
    "Alabama": "AL",
    "Alaska": "AK",
    "Arizona": "AZ",
    "Arkansas": "AR",
    "California": "CA",
    "Colorado": "CO",
    "Connecticut": "CT",
    "Delaware": "DE",
    "District of Columbia": "DC",
    "Florida": "FL",
    "Georgia": "GA",
    "Hawaii": "HI",
    "Idaho": "ID",
    "Illinois": "IL",
    "Indiana": "IN",
    "Iowa": "IA",
    "Kansas": "KS",
    "Kentucky": "KY",
    "Louisiana": "LA",
    "Maine": "ME",
    "Maryland": "MD",
    "Massachusetts": "MA",
    "Michigan": "MI",
    "Minnesota": "MN",
    "Mississippi": "MS",
    "Missouri": "MO",
    "Montana": "MT",
    "Nebraska": "NE",
    "Nevada": "NV",
    "New Hampshire": "NH",
    "New Jersey": "NJ",
    "New Mexico": "NM",
    "New York": "NY",
    "North Carolina": "NC",
    "North Dakota": "ND",
    "Ohio": "OH",
    "Oklahoma": "OK",
    "Oregon": "OR",
    "Pennsylvania": "PA",
    "Rhode Island": "RI",
    "South Carolina": "SC",
    "South Dakota": "SD",
    "Tennessee": "TN",
    "Texas": "TX",
    "Utah": "UT",
    "Vermont": "VT",
    "Virginia": "VA",
    "Washington": "WA",
    "West Virginia": "WV",
    "Wisconsin": "WI",
    "Wyoming": "WY",
}
# Two-letter codes that are also everyday words are only trusted after "City, ".
AMBIGUOUS_CODES = {"IN", "OR", "ME", "OK", "HI", "OH", "DE", "LA", "MA", "PA", "CO", "AL", "ID", "MO", "NE", "SC"}
CODES = set(STATES.values())

# Phrases that name a place but not a state, removed before matching.
NOT_STATES = re.compile(
    r"(?i)New York City|\bNYC\b|Washington,? D\.?C\.?(?: area| metro)?|"
    r"West Virginia|Washington University|University of \w+|Kansas City|Virginia Beach|Indiana(?:polis)|Oklahoma City|Iowa City"
)
DC = re.compile(r"(?i)Washington,? D\.?C\.?|District of Columbia|\bD\.C\.")
WA_STATE = re.compile(r"(?i)Washington State|State of Washington")

STATE_RX = re.compile(r"\b(" + "|".join(sorted((re.escape(s) for s in STATES), key=len, reverse=True)) + r")\b")
CODE_RX = re.compile(r"(?:(?<=, )|(?<=\()|(?<=\b))(" + "|".join(sorted(CODES)) + r")\b(?!['’]|\.\w)")

# Sentence must look like it is about where people can work from.
TOPIC = re.compile(
    r"(?i)\b(hire|hiring|employ|reside|residents?|live|living|based|located|location|work (?:from|remotely)|"
    r"remote|states?\b|eligib|open to|candidates (?:in|from|outside)|commut|relocat|on-?site|in[- ]office|hybrid)"
)
# Legal and pay notices that list states without limiting hiring: always skipped.
NOISE = re.compile(
    r"(?i)pay (?:range|transparency|equity|scale)|salary|compensation|wage|base pay|\$\s?\d|\branges?\b|"
    r"conviction|arrest record|fair chance|paid (?:sick|family|leave)|leave law|benefit|reasonable accommodation|"
    r"equal (?:employment )?opportunity|discriminat|public policy|\bAct\b|\blaws?\b|sales tax|privacy|CCPA|"
    r"encourage you to read|information for \w+ residents|\bnotice\b"
)
# Context that names states for other reasons (offices, customers): skipped unless
# the sentence also says who can be hired.
CONTEXT = re.compile(
    r"(?i)\boffices?\b|office spaces?|headquarter|\bHQ\b|our (?:customers|clients|members|users)|patients|"
    r"serving|customers in|founded|employees (?:in|across)|locations across|(?:onsite|on-site|office) locations|we have (?:onsite|offices)|teammates across|hubs?\b|basecamps?"
)
# The posting hires anywhere in the US: a state named alongside doesn't limit it.
ANYWHERE = re.compile(
    r"(?i)anywhere in the (?:U\.?S\.?A?|United States)|within the (?:U\.?S\.?A?|United States)\b(?!,? (?:except|excluding))|"
    r"all 50 (?:U\.?S\.? )?states|contiguous (?:U\.?S\.? )?states|continental (?:U\.?S\.?|United States)|\banywhere\b|\bremote,? \(?(?:US|USA|U\.S\.?A?\.?|United States)\b|or remote\b|"
    r"(?:open|available) to (?:remote )?(?:candidates|applicants) (?:anywhere|across|throughout)"
)
# Wishes, not limits.
PREFER = re.compile(r"(?i)\bprefer|\bideal(?:ly)?\b|priorit|\bplus\b|encourage|strong preference")
# Wording that makes a state list a real hiring list.
HIRE_LIST = re.compile(
    r"(?i)\bapproved\b|\bregistered\b|\b(?:able|eligible|authorized|permitted) to (?:hire|employ|work)|"
    r"\bcan (?:hire|employ)|\bhir(?:e|ing) (?:in|from)\b|\bemploy (?:individuals|people|candidates|team members|those)|"
    r"\bfollowing (?:U\.?S\.? )?states\b|open to (?:those|candidates|applicants|residents)?\s*(?:who are )?(?:based|located|resid|living)|"
    r"\bopen to (?:remote )?(?:candidates|applicants|residents|individuals) (?:in|from)\b|"
    r"\bmust (?:live|reside|be (?:based|located|a resident))|\bwork location is in\b|\breside in\b|residents of"
)

DENY = re.compile(
    r"(?i)\bexcept(?:ing|ion of)?\b|\bexclud(?:e|es|ed|ing)\b|\boutside (?:of )?(?=\w)|\bother than\b|"
    r"\bnot (?:currently |presently |yet )?(?:hiring|able|eligible|available|open|considering|accepting)\b|"
    r"\bunable to\b|\bcannot\b|\bcan['’]?t\b|\bdo(?:n['’]t| not) (?:currently )?(?:hire|employ)|\b(?:do|does|are|is) not (?:currently )?(?:hire|employ|have|support|registered)|"
    r"\bnot (?:in|from)\b|\bno (?:candidates|applicants|residents)\b|\brestricted from\b"
)
ALLOW = re.compile(
    r"(?i)\bapproved\b|\bregistered\b|\b(?:able|eligible|authorized|permitted) to (?:hire|employ|work)|"
    r"\bcan (?:hire|employ)|\bhir(?:e|ing) (?:in|from)\b|\bemploy (?:individuals|people|candidates|team members)?|"
    r"\bopen to (?:remote )?(?:those |candidates |applicants )?(?:in|from|based|located|residing)|"
    r"\b(?:reside|residing|live|living|located|based|work) (?:in|within|from|out of)\b|\bwork location is in\b"
)
# A "based in" mention only matters when it is about the job or the candidate.
ABOUT_ROLE = re.compile(
    r"(?i)\b(?:role|position|job|you|your|candidates?|applicants?|hybrid|on-?site|local|"
    r"location|preferred|engineers?|work is performed)\b|^\W*[A-Z][\w .]+, [A-Z]{2}\b"
)
# Single-place "based in"-style mentions: worth a look, never a rejection.
WEAK = re.compile(r"(?i)\b(?:based|located|located in|on-?site|in[- ]office|hybrid)\b")
COMMUTE = re.compile(
    r"(?i)commut(?:e|ing|able) (?:distance|radius)|within (?:a )?\d+[- ]?(?:mile|mi\b|km)|"
    r"(?:\d|three|two|four|five)\+? days (?:a|per|each) week|relocat(?:e|ion) (?:to|is required)"
)
# A commute/office rule that only applies to people who already live nearby.
CONDITIONAL = re.compile(
    r"(?i)\b(?:team members|employees|associates|candidates|applicants|those|locals?|anyone|people)\b[^.]{0,40}?"
    r"\b(?:within|near|local|who (?:live|reside))|\bif (?:you are |you['’]re )?(?:local|located|you (?:live|reside))|"
    r"\bif this (?:role|position) is\b|\bfor (?:locals|team members|employees)\b|\bif local\b|"
    r"\bwho are (?:based|located)|\b(?:based|located) in (?:those|these|one of (?:those|these))|"
    r"\b(?:roles|positions|jobs) (?:posted|based|located) in\b|-based (?:employees|team members|candidates|staff)\b|"
    r"\beligible for hybrid|\bhybrid (?:is )?(?:available|optional)"
)
# Wording that makes an office rule a hard requirement.
STRONG = re.compile(
    r"(?i)\brequire[sd]?\b|\bmust\b|\bmandatory\b|\bminimum (?:of )?\d|\bat least \d|"
    r"\bthis is an? (?:hybrid|on-?site|in-office)\b|\bhas a hybrid schedule|local candidates only|\bonly\b|"
    r"\b(?:live in or (?:are )?|be )?willing to relocate to\b"
)
# The posting also offers a remote option, so an office rule isn't a hard requirement.
OPTIONAL_REMOTE = re.compile(
    r"(?i)may be considered|considered for (?:a )?(?:100% )?remote|welcomes? remote|remote candidates? (?:will be |are |is )?"
    r"(?:acceptable|considered|welcome)|open to remote|remote (?:is )?(?:also )?(?:an )?option|case[- ]by[- ]case|"
    r"\bor remote\b|\(remote\)|encouraged to"
)
ONSITE = re.compile(r"(?i)\b(?:hybrid|on-?site|in[- ]office|in the office)\b")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z*(])|\n+")


def load_profile(path):
    path = Path(path)
    if not path.exists():
        sys.exit(f'missing {path}: needs home_states = ["MD", ...]')
    p = tomllib.loads(path.read_text())
    states = [s.upper() for s in p["location"]["home_states"]]
    bad = [s for s in states if s not in CODES]
    if bad:
        sys.exit(f"{path}: unknown state codes {bad}")
    area = p["location"].get("commute_area", [])
    alts = []
    for place in area:  # "Salem, OR" must say OR/Oregon; "Beaverton" matches alone
        city, _, st = place.partition(",")
        st = st.strip()
        full = next((n for n, c in STATES.items() if c == st), st)
        alts.append(re.escape(city.strip()) + (rf",?\s*(?:{st}|{full})\b" if st else r"\b"))
    area_rx = re.compile(r"(?i)\b(?:" + "|".join(alts) + ")") if alts else re.compile(r"(?!x)x")
    return {"home_states": states, "area_rx": area_rx, "relocate": p["location"].get("willing_to_relocate", False)}


def _drop_stateless_parens(s):
    def repl(m):
        inner = NOT_STATES.sub(" ", m.group(0))
        return m.group(0) if (STATE_RX.search(inner) or _codes(inner)) else " "

    return re.sub(r"\([^()]*\)", repl, s)


def _codes(s):
    out = []
    for m in CODE_RX.finditer(s):
        code = m.group(1)
        if code in AMBIGUOUS_CODES:
            before = s[max(0, m.start() - 30) : m.start()]
            after = s[m.end() : m.end() + 6]
            # only "Philadelphia, PA" or inside a list of codes ("OH, PA, TN")
            if not (
                re.search(r"[A-Z][a-z]+(?: [A-Z][a-z]+)*,\s*$|\b[A-Z]{2},\s*$", before)
                or re.match(r",\s*[A-Z]{2}\b", after)
            ):
                continue
        out.append((m.start(), code))
    return out


def states_in(sentence):
    """[(position, code)] for each state named, DC and Washington State included."""
    found = [(m.start(), "DC") for m in DC.finditer(sentence)]
    found += [(m.start(), "WA") for m in WA_STATE.finditer(sentence)]
    cleaned = NOT_STATES.sub(lambda m: " " * len(m.group(0)), sentence)
    cleaned = WA_STATE.sub(lambda m: " " * len(m.group(0)), cleaned)
    found += [(m.start(), STATES[m.group(1)]) for m in STATE_RX.finditer(cleaned)]
    found += _codes(cleaned)
    seen, out = set(), []
    for pos, code in sorted(found):
        if code not in seen:
            seen.add(code)
            out.append((pos, code))
    return out


def classify(sentence):
    """(allowed codes, denied codes) named in one sentence."""
    s = _drop_stateless_parens(sentence)
    denies = [(m.start(), m.end()) for m in DENY.finditer(s)]
    # an allow phrase inside or right after a deny phrase belongs to it ("not able to hire in")
    allows = [m.start() for m in ALLOW.finditer(s) if not any(a <= m.start() <= b + 12 for a, b in denies)]
    marks = [(a, "deny") for a, _ in denies] + [(p, "allow") for p in allows]
    allowed: set[str] = set()
    denied: set[str] = set()
    for pos, code in states_in(s):
        before = [kind for p, kind in sorted(marks) if p < pos]
        (denied if before and before[-1] == "deny" else allowed).add(code)
    return allowed, denied


def sentences(lines):
    """(sentence, context): context adds the next few lines, for lists that continue
    below a sentence ("must reside within 30 miles of one of: Boston, MA; ...")."""
    for i, line in enumerate(lines):
        line = line.lstrip("-•* ").strip()
        ctx = " ".join([line] + [ln for ln in lines[i + 1 : i + 6]])
        for s in SENTENCE_SPLIT.split(line):
            s = s.strip()
            if 12 < len(s) < 1500:
                yield s, s + " " + ctx


def check(lines, profile, workplace="", location="", title=""):
    """Verdict for one posting. lines: description lines (no Built In chrome);
    workplace/location: Built In's fields ("Hybrid", "Baltimore, MD, USA")."""
    home = set(profile["home_states"])
    area = profile["area_rx"]
    allow_lists, deny, warns, office = [], [], [], []
    for s, ctx in sentences(lines):
        if NOISE.search(s) or not TOPIC.search(s):
            continue
        if COMMUTE.search(s) or (ONSITE.search(s) and re.search(r"(?i)\brelocat", s)):
            if area.search(ctx):
                warns.append(("office or commute rule names a place in your area", s))
            elif not (CONDITIONAL.search(s) or OPTIONAL_REMOTE.search(s)):
                office.append(("requires office days, a commute radius or relocation outside your area", s))
            continue
        a, d = classify(s)
        if d and (HIRE_LIST.search(s) or re.search(r"(?i)hir|employ|candidates|open to|remote|work", s)):
            deny.append((d, s))
        if (
            ONSITE.search(s)
            and a
            and not area.search(s)
            and not re.search(r"(?i)\bremote\b", s)
            and ABOUT_ROLE.search(s)
            and not CONTEXT.search(s)
            and not CONDITIONAL.search(s)
        ):
            office.append(("on-site or hybrid in " + ", ".join(sorted(a)) + ", outside your area", s))
            continue
        if not a or ANYWHERE.search(s) or area.search(s):
            continue
        if HIRE_LIST.search(s) and not PREFER.search(s) and (not CONTEXT.search(s) or len(a) >= 3):
            allow_lists.append((a, s))
        elif not (a & home) and not CONTEXT.search(s) and (WEAK.search(s) or PREFER.search(s)) and ABOUT_ROLE.search(s):
            warns.append((("prefers " if PREFER.search(s) else "mentions being based in ") + ", ".join(sorted(a)), s))
    if re.search(r"(?i)hybrid|in-office", workplace or "") and not re.search(r"(?i)remote", workplace or ""):
        if location and area.search(location):
            warns.append((f"{workplace} in {location}, in your area", f"{workplace} · {location}"))
        else:
            office.append(
                (f"Built In lists it as {workplace} ({location or 'location not given'})", f"{workplace} · {location}")
            )
    if re.search(r"(?i)\blocal(?: candidates?)? only\b|\bon-?site only\b", title or "") and not area.search(title):
        office.append(("title says local candidates only", title))
    # An office rule only disqualifies when it's clearly required. If the posting or
    # Built In also offers remote, it must be stated as a requirement (Mark43: "based
    # in Boston with a hybrid schedule" on an In-Office-or-Remote listing only warns).
    remote_offered = bool(re.search(r"(?i)remote", workplace or "")) or any(
        OPTIONAL_REMOTE.search(s) and re.search(r"(?i)remote", s) for s, _ in sentences(lines)
    )
    keep: list[tuple[str, str]] = []
    for why, line in office:
        weak = PREFER.search(line) or (remote_offered and not STRONG.search(line))
        (warns if weak else keep).append((why, line))
    office = keep

    denied = set().union(*(d for d, _ in deny)) if deny else set()
    allowed = set().union(*(a for a, _ in allow_lists)) if allow_lists else set()
    ok_states = (allowed & home if allow_lists else home) - denied
    evidence = [s for _, s in deny if _ & home] + [s for _, s in allow_lists]
    result: dict[str, Any] = {"ok_states": sorted(ok_states), "denied": sorted(home - ok_states), "warnings": warns}
    if office:
        result.update(verdict="excluded", reason=office[0][0], evidence=[o[1] for o in office[:2]])
    elif not ok_states:
        result.update(
            verdict="excluded",
            reason=("hires only in listed states, none of " + "/".join(sorted(home)))
            if allow_lists
            else "excludes " + "/".join(sorted(denied & home)),
            evidence=evidence[:2],
        )
    elif ok_states != home:
        result.update(
            verdict="limited",
            reason="not " + "/".join(sorted(home - ok_states)) + "; fine from " + "/".join(sorted(ok_states)),
            evidence=evidence[:2],
        )
    elif allow_lists:
        result.update(verdict="ok", reason="hiring list includes " + "/".join(sorted(ok_states)), evidence=evidence[:1])
    elif warns:
        result.update(verdict="warn", reason=warns[0][0], evidence=[w[1] for w in warns[:2]])
    else:
        result.update(verdict="none", reason="no state limits found", evidence=[])
    return result


def posting_file(path):
    """(lines, workplace) from a jobs/postings/<id>.md file."""
    text = Path(path).read_text()
    head, _, body = text.partition("\n---\n")
    meta = head.splitlines()[3] if len(head.splitlines()) > 3 else ""
    lines = [ln[2:] if ln.startswith("- ") else ln for ln in body.splitlines() if ln and not ln.startswith("## ")]
    parts = meta.split(" · ")
    return lines, parts[0], head.splitlines()[0].lstrip("# "), parts[1] if len(parts) > 1 else ""
