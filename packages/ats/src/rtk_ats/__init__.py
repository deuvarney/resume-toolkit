"""Clients for public job-board feeds (no login, what the boards' own pages use).

Sources (all public, unauthenticated, what the platforms' own job pages use):
  Greenhouse  boards-api.greenhouse.io/v1/boards/<board>/jobs[/<id>?questions=true]
  Ashby       api.ashbyhq.com/posting-api/job-board/<org> (documented) and the form
              query jobs.ashbyhq.com's own page makes (non-user-graphql ApiJobPosting)
  Lever       api.lever.co/v0/postings/<co> (documented) and the public /apply page

Identifies honestly (named user agent), paces 1.5-3s per request, caps requests per
run, and caches every response (the caller's cache_dir) so reruns cost nothing. Workday,
iCIMS, Taleo etc. have no public form feed: open those in your own browser.
"""

import datetime as dt
import hashlib
import html
import json
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = "resume-toolkit-ats/1.0 (personal job-search script; one person, low volume)"
DELAY = (1.5, 3.0)
CACHE_DAYS = 7


class AtsError(Exception):
    """A URL or board this module can't read."""


class Budget(Exception):
    pass


class Http:
    """Polite GET/POST with a request cap, a pause between requests, and a
    response cache (cache_dir) so reruns cost nothing."""

    def __init__(self, max_requests, cache_dir, delay=DELAY, cache_days=CACHE_DAYS):
        self.left, self.sent, self.last = max_requests, 0, 0.0
        self.cache, self.delay = Path(cache_dir), (max(1.0, delay[0]), max(1.0, *delay))
        self.cache_days = cache_days

    def get(self, url, body=None, use_cache=True):
        key = hashlib.sha1((url + (body or "")).encode()).hexdigest()[:20]
        path = self.cache / f"{key}.json"
        if use_cache and path.exists() and time.time() - path.stat().st_mtime < self.cache_days * 86400:
            c = json.loads(path.read_text())
            return c["status"], c["text"]
        if self.left <= 0:
            raise Budget("request cap reached")
        wait = self.last + random.uniform(*self.delay) - time.time()
        if wait > 0:
            time.sleep(wait)
        self.left, self.sent = self.left - 1, self.sent + 1
        headers = {"User-Agent": UA, "Accept": "application/json, text/html"}
        if body:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body.encode() if body else None, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                status, text = r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            status, text = e.code, ""
            if e.code in (429, 503):
                raise Budget(f"HTTP {e.code} from {url.split('/')[2]}: stopping (rate limited)") from None
        finally:
            self.last = time.time()
        # Cache successes and "not found" only: a server error (500, 502, 504, ...) is
        # passing, and replaying it from cache would make every retry fail without a request.
        if status < 300 or status == 404:
            self.cache.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"url": url, "status": status, "text": text}))
        return status, text


def strip_html(s):
    s = re.sub(r"<li[^>]*>", "\n• ", s or "", flags=re.I)
    s = re.sub(r"<(br|p|div|ul|ol|h[1-6])[^>]*>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return [" ".join(ln.split()) for ln in s.split("\n") if ln.strip()]


# --------------------------------------------------------------------- platforms
# Each returns {"platform", "board", "id", "title", "location", "url", "lines", "questions"}
# questions: [{"label", "type", "required", "options", "section"}]

GH_TYPES = {
    "input_text": "text",
    "textarea": "long text",
    "input_file": "file",
    "multi_value_single_select": "select",
    "multi_value_multi_select": "multi-select",
    "input_hidden": "hidden",
}


def epoch_ms_iso(ms):
    """Lever's createdAt (milliseconds since 1970, UTC) as an ISO timestamp; "" if missing."""
    try:
        return dt.datetime.fromtimestamp(int(ms) / 1000, dt.UTC).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def gh_jobs(http, board):
    st, t = http.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs")
    if st != 200:
        return None
    return [
        {
            "id": str(j["id"]),
            "title": j["title"],
            "location": (j.get("location") or {}).get("name", ""),
            # first publication, not the last edit (an edited old posting isn't new)
            "updated": j.get("first_published") or j.get("updated_at", ""),
            "url": j.get("absolute_url", ""),
        }
        for j in json.loads(t).get("jobs", [])
    ]


def gh_job(http, board, jid):
    st, t = http.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{jid}?questions=true")
    if st != 200:
        return None
    d = json.loads(t)
    qs = []
    for section, items in (("application", d.get("questions") or []), ("location", d.get("location_questions") or [])):
        for q in items:
            fields = [f for f in q.get("fields", []) if f.get("type") != "input_hidden"]
            if not fields:
                continue
            qs.append(
                {
                    "label": q.get("label", ""),
                    "type": " / ".join(GH_TYPES.get(f["type"], f["type"]) for f in fields),
                    "required": bool(q.get("required")),
                    "section": section,
                    "options": [v.get("label", "") for f in fields for v in (f.get("values") or [])][:15],
                }
            )
    dq = d.get("demographic_questions") or {}
    for q in dq.get("questions", []) if isinstance(dq, dict) else []:
        qs.append(
            {
                "label": q.get("label", ""),
                "type": "demographic",
                "required": bool(q.get("required")),
                "section": "demographic",
                "options": [],
            }
        )
    for c in d.get("compliance") or []:
        for q in c.get("questions", []):
            qs.append(
                {
                    "label": q.get("label", ""),
                    "type": "compliance",
                    "required": bool(q.get("required")),
                    "section": "demographic",
                    "options": [],
                }
            )
    return {
        "platform": "greenhouse",
        "board": board,
        "id": str(jid),
        "title": d.get("title", ""),
        "location": (d.get("location") or {}).get("name", ""),
        "url": d.get("absolute_url", ""),
        "lines": strip_html(html.unescape(d.get("content", ""))),
        "questions": qs,
        "html": html.unescape(d.get("content", "")),
        "updated": d.get("first_published") or d.get("updated_at", ""),
        # the job's offices, as the job page lists them (#19)
        "locations": [o.get("location") or o.get("name") or "" for o in d.get("offices") or [] if isinstance(o, dict)],
    }


ASHBY_Q = (
    "query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { "
    "jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { "
    "id title descriptionHtml applicationForm { sections { title fieldEntries { ... on FormFieldEntry "
    "{ isRequired field } } } } surveyForms { sections { fieldEntries { ... on FormFieldEntry "
    "{ isRequired field } } } } } }"
)


def ashby_jobs(http, org):
    st, t = http.get(f"https://api.ashbyhq.com/posting-api/job-board/{org}")
    if st != 200:
        return None
    jobs = json.loads(t).get("jobs", [])
    return [
        {
            "id": j["id"],
            "title": j["title"],
            "location": j.get("location", "") + (" (remote)" if j.get("isRemote") else ""),
            # the primary place and the others the board lists (#19)
            "locations": [j.get("location", "")]
            + [x.get("location", "") for x in j.get("secondaryLocations") or [] if isinstance(x, dict)],
            "updated": j.get("publishedAt", ""),
        }
        for j in jobs
    ]


def ashby_job(http, org, jid):
    body = json.dumps(
        {
            "operationName": "ApiJobPosting",
            "query": ASHBY_Q,
            "variables": {"organizationHostedJobsPageName": org, "jobPostingId": jid},
        }
    )
    st, t = http.get("https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting", body=body)
    if st != 200:
        return None
    p = (json.loads(t).get("data") or {}).get("jobPosting")
    if not p:
        return None
    qs = []
    forms = [("application", p.get("applicationForm") or {})] + [("demographic", s) for s in p.get("surveyForms") or []]
    for section, form in forms:
        for sec in form.get("sections", []):
            for e in sec.get("fieldEntries", []):
                f = e.get("field") or {}
                if not f.get("title"):
                    continue
                qs.append(
                    {
                        "label": f["title"],
                        "type": (f.get("type") or "").lower(),
                        "required": bool(e.get("isRequired")),
                        "section": section,
                        "options": [v.get("label", "") for v in f.get("selectableValues") or []][:15],
                    }
                )
    return {
        "platform": "ashby",
        "board": org,
        "id": jid,
        "title": p.get("title", ""),
        "location": "",
        "url": f"https://jobs.ashbyhq.com/{org}/{jid}",
        "lines": strip_html(p.get("descriptionHtml", "")),
        "questions": qs,
        "html": p.get("descriptionHtml", ""),
    }


def lever_jobs(http, co):
    st, t = http.get(f"https://api.lever.co/v0/postings/{co}?mode=json")
    if st != 200:
        return None
    d = json.loads(t)
    if not isinstance(d, list):
        return None
    return [
        {
            "id": j["id"],
            "title": j["text"],
            "location": " ".join(
                x for x in [(j.get("categories") or {}).get("location", ""), j.get("workplaceType", "")] if x
            ),
            "_desc": [j.get("descriptionPlain", "")]
            + [ln["text"] + ": " + " ".join(strip_html(ln.get("content", ""))) for ln in j.get("lists", [])]
            + [j.get("additionalPlain", "")],
            # the same posting as HTML with its section headings kept (for the stack check)
            "_html": (j.get("description") or "")
            + "".join(f"<h3>{ln.get('text', '')}</h3><ul>{ln.get('content', '')}</ul>" for ln in j.get("lists", []))
            + (j.get("additional") or ""),
            "workplace": j.get("workplaceType", ""),
            "locations": list((j.get("categories") or {}).get("allLocations") or []),  # #19
            "updated": epoch_ms_iso(j.get("createdAt")),
        }
        for j in d
    ]


def lever_job(http, co, jid, desc=None):
    st, t = http.get(f"https://jobs.lever.co/{co}/{jid}/apply")
    if st != 200:
        return None
    qs = []
    for block in re.split(r'<li class="application-question', t)[1:]:
        block = block.split("</li>\n", 1)[0] if "</li>\n" in block else block[:6000]
        lab = re.search(r'class="application-label[^"]*">(.*?)</div>', block, re.S)
        if not lab:
            continue
        label = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", lab.group(1))).split())
        required = "✱" in label or "required" in block[:400]
        label = label.replace("✱", "").strip()
        kind = (
            "long text"
            if "<textarea" in block
            else "select"
            if "<select" in block
            else "multi-select"
            if 'type="checkbox"' in block
            else "select"
            if 'type="radio"' in block
            else "file"
            if 'type="file"' in block
            else "text"
        )
        opts = re.findall(r'<option[^>]*value="([^"]+)"', block) or re.findall(
            r'type="(?:radio|checkbox)"[^>]*value="([^"]+)"', block
        )
        qs.append(
            {
                "label": label,
                "type": kind,
                "required": required,
                "section": "application",
                "options": [html.unescape(o) for o in opts][:15],
            }
        )
    title = re.search(r"<h2[^>]*>(.*?)</h2>", t, re.S)
    if desc is None:
        st2, t2 = http.get(f"https://api.lever.co/v0/postings/{co}/{jid}?mode=json")
        desc = strip_html(json.loads(t2).get("descriptionPlain", "")) if st2 == 200 else []
    return {
        "platform": "lever",
        "board": co,
        "id": jid,
        "title": html.unescape(title.group(1).strip()) if title else "",
        "location": "",
        "url": f"https://jobs.lever.co/{co}/{jid}",
        "lines": [ln for x in desc for ln in x.split("\n") if ln.strip()],
        "questions": qs,
    }


def parse_url(url, board=None):
    m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        return "ashby", m.group(1), m.group(2)
    m = re.search(r"jobs\.lever\.co/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        return "lever", m.group(1), m.group(2)
    m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([^/?#&]+)/jobs/(\d+)", url)
    if m:
        return "greenhouse", m.group(1), m.group(2)
    m = re.search(r"[?&](?:gh_jid|token)=(\d+)", url)
    if m and board:
        return "greenhouse", board, m.group(1)
    if m:
        raise AtsError(
            "This is a Greenhouse job on the company's own site: add --board <name> "
            "(the name in its boards.greenhouse.io link, often the company name)."
        )
    if re.search(r"myworkdayjobs|icims|taleo|successfactors|oraclecloud", url):
        raise AtsError("Workday/iCIMS/Taleo-style site: no public form feed. Open it in your own browser.")
    raise AtsError("Couldn't tell the hiring platform from this URL.")


def get_job(http, platform, board, jid):
    return {"greenhouse": gh_job, "ashby": ashby_job, "lever": lever_job}[platform](http, board, jid)


# -------------------------------------------------------------- question mapping


LISTERS = {"greenhouse": gh_jobs, "ashby": ashby_jobs, "lever": lever_jobs}


def slugs(company):
    base = re.sub(
        r"(?i)[,.]?\s+(inc|llc|ltd|corp|corporation|co|company|technologies|labs|group|holdings|ai|hq)\.?$",
        "",
        company.strip(),
    )
    base = re.sub(r"\(.*?\)", "", base)
    words = re.findall(r"[a-z0-9]+", base.lower())
    out = ["".join(words)]
    if len(words) > 1:
        out.append("-".join(words))
    return [s for s in dict.fromkeys(out) if s]


def find_board(http, company):
    for slug in slugs(company):
        for platform, lister in LISTERS.items():
            jobs = lister(http, slug)
            if jobs:
                return platform, slug, jobs
    return None, None, None
