"""The job watcher engine. A *profile* (user/toolkit.toml) picks the plugins:

    sources  find jobs          (e.g. boards, himalayas)
    checks   decide about them  (title, us_location, stack, eligibility)
    scorers  build the 0-100 fit score and annotate cards
    outputs  show the results   (viewer, report)

The engine owns everything between them: dedupe (seen.json, by job ID), the
day's merged state (repeat-safe), saved postings, live progress, Ctrl-C/crash
recovery, the run lock, and the retry list (retry.json: job pages that failed to
load, tried first next run, up to 3 times). It never talks to a website itself.
"""

import datetime as dt
import fcntl
import hashlib
import json
import logging
import logging.handlers
import re
import subprocess
import sys
import time
import urllib.error
from typing import Any

from rtk_core.api import DROP, NON_US, Filters, RateLimited, empty_check
from rtk_core.config import ConfigError
from rtk_core.plugins import create
from rtk_core.util import (
    CorruptFile,
    age_minutes,
    days_between,
    job_dates,
    load_json,
    load_state,
    salary_range,
    skill_list,
    write_atomic,
)

log = logging.getLogger("jobwatch")
EMPTY_STATE: dict[str, Any] = {"matches": {}, "rejected": {}, "non_us": {}, "runs": []}


# ----------------------------------------------------------------------- pipeline
class Pipeline:
    """The plugins one run uses, in profile order."""

    def __init__(self, sources, checks, scorers, outputs, profile_name="custom", jobs_dir=None):
        self.sources = {s.name: s for s in sources}
        self.checks, self.scorers, self.outputs = list(checks), list(scorers), list(outputs)
        self.profile_name, self.jobs_dir = profile_name, jobs_dir
        self._day, self._runs = "", []  # the day being viewed (views()), for backfilling dates
        # saved jobs from before jobs carried a "source" ([jobwatch] default_source)
        self.default_source = "unknown"

    @classmethod
    def from_profile(cls, ctx, profile):
        make = lambda kind, key: [create(kind, n, ctx) for n in profile.get(key, [])]  # noqa: E731
        pipe = cls(
            make("source", "sources"),
            make("check", "checks"),
            make("scorer", "scorers"),
            make("output", "outputs"),
            profile.get("name", "custom"),
            ctx.paths.jobs,
        )
        if ctx.config is not None:
            pipe.default_source = ctx.config.section("jobwatch").get("default_source", "unknown")
            try:
                pipe.set_filters(lambda src: ctx.config.filters(profile, src.settings))
            except ValueError as e:
                raise ConfigError(f"profile {pipe.profile_name!r}: {e}") from None
        return pipe

    def set_filters(self, filters_for, **override):
        """Give every source its Filters: filters_for(source) -> Filters, with
        `override` on top (e.g. days and max_jobs from the command line)."""
        for src in self.sources.values():
            base = filters_for(src) if filters_for else Filters()
            src.use_filters(Filters.from_dict({k: v for k, v in override.items() if v is not None}, base))

    def describe(self):
        return " · ".join(
            f"{k}: {', '.join(v) or '-'}"
            for k, v in (
                ("sources", list(self.sources)),
                ("checks", [c.name for c in self.checks]),
                ("scorers", [s.name for s in self.scorers]),
                ("outputs", [o.name for o in self.outputs]),
            )
        )

    # ------------------------------------------------------------- checks
    def prefilter(self, job):
        for c in self.checks:
            verdict = c.prefilter(job)
            if verdict is not None:
                return verdict
        return None

    def run_checks(self, job, lines):
        job["check"] = empty_check()
        for c in self.checks:
            c.check(job, lines)
        for c in self.checks:
            c.after_checks(job)

    # -------------------------------------------------------------- views
    def posting_text(self, j):
        """The saved description (jobs/postings/<id>.md), body only, for the expander."""
        rel = j.get("posting")
        path = self.jobs_dir / rel if rel and self.jobs_dir else None
        if not path or not path.exists():
            return None
        body = path.read_text().split("\n---\n", 1)
        return body[1].strip() if len(body) > 1 else None

    def view(self, j, status, is_new):
        """The fields the results page needs for one job, annotated and scored."""
        return self.score(self.card(j, status, is_new), j)

    def card(self, j, status, is_new):
        """One job's card before annotation and scoring (see score())."""
        r = j.get("check", {})
        skills = skill_list(x.strip() for x in (j.get("top_skills") or "").split(",") if x.strip())
        low, high = salary_range(j.get("salary"))
        # entries saved before warnings carried a reason
        old_reason = (
            "named alongside a language you have"
            if r.get("has_required_section", True)
            else "mentioned, but no clear required section"
        )
        v = {
            k: j.get(k, "")
            for k in ("id", "title", "company", "url", "location", "workplace", "level", "salary", "posted")
        }
        v["source"] = j.get("source") or self.default_source
        v["industries"] = j.get("industries", [])
        v["hq"], v["employees"] = j.get("hq", ""), j.get("employees")
        v["apply_url"] = j.get("apply_url", "")  # the company's application page, when the source gives one
        v["locations"] = [  # every place, when the source gives them (#19)
            p if isinstance(p, dict) else {"name": str(p), "us": None} for p in j.get("locations") or []
        ]
        v.update(
            status=status,
            is_new=is_new,
            salary_low=low,
            salary_high=high,
            age_minutes=age_minutes(j.get("posted")),
            skills=skills,
            lacking_skills=[],
            my_skills=[],
            flags=r.get("flags", []),
            has_required_section=r.get("has_required_section", True),
            warnings=[
                {"stacks": hits, "line": line, "reason": why[0] if why else old_reason}
                for hits, line, *why in r.get("soft", [])
            ],
            less_preferred=j.get("less_preferred", []),
            posting=j.get("posting"),
            description=self.posting_text(j),
            applied=None,
            repost_of=j.get("repost_of"),
        )
        v["posted_at"], v["found_at"] = job_dates(j, self._day, self._runs)
        return v

    def score(self, v, j):
        """Annotate a card (checks, then scorers) and give it its 0-100 score."""
        r = j.get("check", {})
        for c in self.checks:
            c.annotate(v, j)
        for s in self.scorers:
            s.annotate(v, j)
        total, why = 0.0, []
        for s in self.scorers:
            pts, reasons = s.score(v, j)
            total += pts
            why += reasons
        v["score"], v["score_why"] = max(0, min(100, round(total))), why
        if v["status"] == "rejected":
            v["blockers"] = sorted({h for hs, *_ in r["blockers"] for h in hs})
            v["blocker_line"] = r["blockers"][0][1]
        return v

    def views(self, state, day=""):
        runs = state["runs"]
        self._day, self._runs = day, runs  # older day files: dates backfilled from the run records
        last_n = runs[-1]["n"] if runs else 0
        fresh = lambda j: len(runs) > 1 and j.get("run") == last_n  # noqa: E731
        pairs = (
            [(j, "less" if j.get("less_preferred") else "match") for j in state["matches"].values()]
            + [(j, "rejected") for j in state["rejected"].values()]
            + [(j, "non_us") for j in state["non_us"].values()]
        )
        cards = [(self.card(j, status, fresh(j)), j) for j, status in pairs]
        out = [v for v, _ in cards]
        link_across_sources(out)
        link_same_text(out)
        combine_linked(out)  # the same job from several sources: each card fills its gaps from the others
        return [self.score(v, j) for v, j in cards]

    def publish(self, label, day, state, live):
        views, url = self.views(state, day), None
        for o in self.outputs:
            url = o.publish(label, day, state, views, live) or url
        return url

    def finish(self, label, day, state):
        views = self.views(state, day)
        for o in self.outputs:
            o.finish(label, day, state, views)


def _norm(s):
    s = re.sub(r"\b(inc|llc|ltd|corp|corporation|co|company)\b", " ", (s or "").lower())
    return " ".join(re.findall(r"[a-z0-9]+", s))


def link_across_sources(views):
    """The same posting found by two sources (e.g. a job site and the company's
    Greenhouse board) gets an "Also on" link on each card. Linked only when it's
    one card per source for that company + title; never hidden or merged, since
    a company can post the same title as different roles."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for v in views:
        groups.setdefault((_norm(v["company"]), _norm(v["title"])), []).append(v)
    for group in groups.values():
        by_source: dict[str, list[dict]] = {}
        for v in group:
            by_source.setdefault(v["source"], []).append(v)
        if len(by_source) < 2 or any(len(vs) > 1 for vs in by_source.values()):
            continue
        for v in group:
            v["also_on"] = [{"source": o["source"], "url": o["url"]} for o in group if o is not v]


# Card fields a card may take from the same job found by another source, when it
# has none of its own. Skills are combined (union) instead.
FILLABLE = ("salary", "level", "location", "hq", "employees", "industries", "description", "posting")


def combine_linked(views):
    """Cards linked by "Also on" are the same job from different sources. Each one
    takes what it lacks from the others (salary, level, location, company info,
    description) and gets the union of their skills, so the score doesn't depend
    on which source found it. `combined` lists what came from where."""
    by_url = {v["url"]: v for v in views}
    for v in views:
        others = [by_url[a["url"]] for a in v.get("also_on", []) if a["url"] in by_url]
        if not others:
            continue
        got = []
        for o in others:
            for key in FILLABLE:
                if not v.get(key) and o.get(key):
                    v[key] = o[key]
                    if key == "salary":
                        v["salary_low"], v["salary_high"] = o.get("salary_low"), o.get("salary_high")
                    if key != "posting":
                        got.append({"field": key, "source": o["source"]})
            extra = [x for x in o.get("skills", []) if x.lower() not in {y.lower() for y in v["skills"]}]
            if extra:
                v["skills"] = v["skills"] + extra
                got.append({"field": "skills", "source": o["source"], "count": len(extra)})
        if got:
            v["combined"] = got


def fingerprint(text):
    """A fingerprint of a posting's text (words only, so "• " vs "- " bullets and
    spacing don't matter), or None when it's too short to tell postings apart."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    if len(words) < 60:
        return None
    return hashlib.sha1(" ".join(words).encode()).hexdigest()[:16]


def link_same_text(views):
    """Cards whose saved descriptions are word-for-word the same: a different
    source gets an "Also on" link (even when the titles differ); the same source
    gets `same_text`, the other listings with that text (one role posted in
    several places, or listed twice). Never hidden or merged: dedupe is by job ID."""
    groups: dict[str, list[dict]] = {}
    for v in views:
        fp = fingerprint(v.get("description"))
        if fp:
            groups.setdefault(fp, []).append(v)
    for group in groups.values():
        if len(group) < 2:
            continue
        for v in group:
            linked = {a["url"] for a in v.get("also_on", [])}
            others = [o for o in group if o is not v]
            for o in others:
                if o["source"] != v["source"] and o["url"] not in linked:
                    v.setdefault("also_on", []).append({"source": o["source"], "url": o["url"]})
            same = [o for o in others if o["source"] == v["source"]]
            if same:
                v["same_text"] = [
                    {k: o.get(k, "") for k in ("id", "title", "company", "location", "url", "status")} for o in same
                ]


# ------------------------------------------------------------------------ helpers
def setup_logging(log_dir):
    """jobs/logs/jobwatch.log: everything, timestamped. jobs/logs/errors.log:
    warnings and errors only, for follow-up. Both rotate (5 x 1 MB)."""
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    log.setLevel(logging.DEBUG)
    for name, level in (("jobwatch.log", logging.DEBUG), ("errors.log", logging.WARNING)):
        h: logging.Handler = logging.handlers.RotatingFileHandler(log_dir / name, maxBytes=1_000_000, backupCount=5)
        h.setLevel(level)
        h.setFormatter(fmt)
        log.addHandler(h)
    if not sys.stderr.isatty():  # scheduled run: mirror INFO+ to stderr
        h = logging.StreamHandler(sys.stderr)
        h.setLevel(logging.INFO)
        h.setFormatter(fmt)
        log.addHandler(h)


class Progress:
    """A terminal progress bar with ETA. Without a terminal, logs plain lines."""

    def __init__(self, label, total):
        self.label, self.total, self.done = label, max(total, 1), 0
        self.start = time.monotonic()
        self.tty = sys.stderr.isatty()
        self.draw("")

    def set_total(self, total):
        self.total = max(total, self.done, 1)

    def step(self, note=""):
        self.done += 1
        self.draw(note)

    def draw(self, note):
        if not self.tty:
            if self.done:
                log.info(f"{self.label} {self.done}/{self.total} {note}".rstrip())
            return
        frac = min(self.done / self.total, 1)
        bar = "█" * int(frac * 28) + "░" * (28 - int(frac * 28))
        eta = ""
        if 0 < self.done < self.total:
            secs = (time.monotonic() - self.start) / self.done * (self.total - self.done)
            eta = f" ~{int(secs // 60)}m{int(secs % 60):02d}s left"
        sys.stderr.write(f"\r\033[K{self.label:<13} {bar} {self.done}/{self.total}{eta}  {note[:40]}")
        sys.stderr.flush()

    def close(self):
        if self.tty:
            sys.stderr.write("\n")


def run_error(run, msg, exc=None, job=None, kind="", attempt=0):
    """Record an error on the day's page and in errors.log (with traceback). A job page
    that couldn't be read is also recorded as a structured record in run["error_jobs"]
    (#4), so the page can name the job, link it and say what happened since; the
    text in run["errors"] stays for older pages and for errors that aren't about a job."""
    text = f"{run['at']}: {msg}"
    run["errors"].append(text)
    if job is not None:
        run.setdefault("error_jobs", []).append(
            {
                "at": run["at"],
                "kind": kind,  # "retry" (queued for the next run), "gave_up", or "failed" (a dry run)
                "attempt": attempt,
                "job_id": job.get("id", ""),
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "source": job.get("source", ""),
                "url": job.get("url", ""),
                "message": str(exc) if exc is not None else msg,
                "text": text,
            }
        )
    if exc is not None and not isinstance(exc, (RateLimited, urllib.error.HTTPError)):
        log.error(msg, exc_info=exc)
    else:
        log.error(msg)


def cap_jobs(jobs, caps):
    """At most caps[source] jobs per source (0 = all), in listing order. When a
    source's jobs carry a "group" (e.g. one company board each), the cap is shared
    round-robin across the groups, so the first group can't take all of it."""
    by_source: dict[str, list[dict]] = {}
    for j in jobs:
        by_source.setdefault(j["source"], []).append(j)
    keep: set[int] = set()
    for name, js in by_source.items():
        cap = caps.get(name) or 0
        if not cap or len(js) <= cap:
            keep.update(id(j) for j in js)
            continue
        groups: dict[str, list[dict]] = {}
        for j in js:
            groups.setdefault(str(j.get("group", "")), []).append(j)
        queues, taken = list(groups.values()), 0
        while taken < cap and any(queues):
            for q in queues:
                if q and taken < cap:
                    keep.add(id(q.pop(0)))
                    taken += 1
    return [j for j in jobs if id(j) in keep]


RETRY_ATTEMPTS = 3  # page loads per job before giving up
RETRY_MAX_AGE_DAYS = 7  # the longest listing window a source offers: older entries are dropped


def load_retry(path):
    """jobs/retry.json: {job id: {"job", "source", "error", "attempts", "first_failed"}}.
    Missing or the wrong shape: an empty list. Unreadable: moved aside (a warning in
    the log) and an empty list, since losing it only means those pages wait for a listing."""
    try:
        data = load_state(path, {})
    except CorruptFile as e:
        log.warning(f"{e}; starting an empty retry list")
        return {}
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, dict):
        return {}
    return {
        k: e
        for k, e in jobs.items()
        if isinstance(e, dict) and isinstance(e.get("job"), dict) and isinstance(e.get("first_failed"), str)
    }


def queue_retry(retry, j, error, attempted=True, day=""):
    """Put a job on the retry list (or count another attempt); returns its entry."""
    job = {k: v for k, v in j.items() if not k.startswith("_")}
    e = retry.get(j["id"]) or {"job": job, "source": j.get("source", ""), "attempts": 0, "first_failed": day}
    e["job"], e["error"] = job, str(error)[:300]
    if attempted:
        e["attempts"] = int(e.get("attempts", 0)) + 1
        e["last_tried"] = day
    retry[j["id"]] = e
    return e


def due_retries(retry, seen, sources, day, run):
    """The retry-list jobs this run should load first (sources in this run only).
    Drops entries already checked (in seen.json) or too old; counts the give-ups."""
    out = []
    for jid, e in list(retry.items()):
        if jid in seen["ids"]:
            del retry[jid]  # checked since (e.g. listed again and loaded)
            continue
        try:
            age = days_between(e["first_failed"], day)
        except ValueError:
            age = RETRY_MAX_AGE_DAYS + 1
        if age > RETRY_MAX_AGE_DAYS or int(e.get("attempts", 0)) >= RETRY_ATTEMPTS:
            del retry[jid]
            run["retry"]["gave_up"] += 1
            run_error(
                run, f"{e['job'].get('url', jid)}: gave up after {e.get('attempts', 0)} attempts: {e.get('error', '')}"
            )
            continue
        if e.get("source") in sources:
            out.append(dict(e["job"]))
    return out


def backfill_texts(jobs_dir, seen):
    """Once: record the description fingerprint of every saved posting (from the
    day files), so a job first shown before fingerprints existed is still recognized
    as a repost. Marks seen["texts_backfilled"]; returns how many it added."""
    if seen.get("texts_backfilled"):
        return 0
    texts, added = seen.setdefault("texts", {}), 0
    for f in sorted(jobs_dir.glob("????-??-??.json")):
        state = load_json(f, {})
        for bucket in ("matches", "rejected"):
            for j in state.get(bucket, {}).values():
                path = jobs_dir / j["posting"] if j.get("posting") else None
                if not path or not path.exists():
                    continue
                fp = fingerprint(path.read_text().split("\n---\n", 1)[-1])
                if fp and fp not in texts:
                    texts[fp] = {"id": j["id"], "day": f.stem, "title": j["title"], "company": j.get("company", "")}
                    added += 1
    seen["texts_backfilled"] = True
    return added


def note_repost(seen, j, lines, day):
    """Remember each description's fingerprint; a new job ID whose text matches a
    job first shown on an earlier day gets `repost_of` (it's still shown)."""
    fp = fingerprint("\n".join(lines))
    if not fp:
        return
    texts = seen.setdefault("texts", {})
    first = texts.get(fp)
    if first and first["id"] != j["id"] and first["day"] < day:
        j["repost_of"] = first
    elif not first:
        texts[fp] = {"id": j["id"], "day": day, "title": j["title"], "company": j.get("company", "")}


def save_posting(jobs_dir, j, lines, day):
    """Keep the employer's description so it survives the listing coming down."""
    d = jobs_dir / "postings"
    d.mkdir(exist_ok=True)
    meta = " · ".join(x for x in [j.get("workplace"), j.get("location"), j.get("level"), j.get("salary")] if x)
    body = [
        f"# {j['title']} — {j['company']}",
        "",
        j["url"],
        meta,
        f"Saved {day} (posted: {j.get('posted', '')})",
        "",
        "---",
        "",
    ]
    for line in lines:
        body.append(line if line.startswith("## ") else ("- " + line[2:] if line.startswith("• ") else line))
    path = d / (re.sub(r"[^\w.-]", "_", j["id"]) + ".md")
    path.write_text("\n".join(body) + "\n")
    return f"postings/{path.name}"


def lock(jobs_dir):
    """The run lock, or None if another run holds it."""
    jobs_dir.mkdir(parents=True, exist_ok=True)
    f = open(jobs_dir / ".lock", "w")  # noqa: SIM115  held open for the whole run: closing it releases the lock
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f


# ---------------------------------------------------------------------------- run
def run(ctx, pipe, days, max_pages, no_open=False, forget_after_days=120):
    """One watcher run. Returns the results page URL (also printed)."""
    jobs_dir = ctx.paths.jobs
    setup_logging(jobs_dir / "logs")
    ctx.log = log
    held = lock(jobs_dir)
    if held is None:
        log.warning("another jobwatch run is in progress; exiting")
        print("another jobwatch run is in progress; exiting", file=sys.stderr)
        return None

    day = ctx.today.isoformat()
    day_file, seen_file, retry_file = jobs_dir / f"{day}.json", jobs_dir / "seen.json", jobs_dir / "retry.json"
    retry: dict[str, Any] = {} if ctx.dry_run else load_retry(retry_file)  # pages that failed to load (#3)
    if ctx.dry_run:
        seen: dict[str, Any] = {"ids": {}, "texts": {}}
        state = json.loads(json.dumps(EMPTY_STATE))
    else:
        try:
            seen = load_state(seen_file, {"ids": {}})
            day_state = load_state(day_file, json.loads(json.dumps(EMPTY_STATE)))
        except CorruptFile as e:
            # never run on (and then save over) an empty state that hides the broken file
            held.close()
            msg = f"{e}. Restore or fix it, then run again (nothing was fetched)."
            log.error(msg)
            sys.exit(msg)
        # drops the retired title-based "keys"; "texts" = description fingerprints (reposts)
        seen = {
            "ids": seen.get("ids", seen),
            "texts": seen.get("texts", {}),
            "texts_backfilled": seen.get("texts_backfilled", False),
        }
        added = backfill_texts(jobs_dir, seen)
        if added:
            log.info(f"recorded {added} saved descriptions, to recognize reposts")
        state = day_state

    label = "dry-run" if ctx.dry_run else day
    run_rec = {
        "n": len(state["runs"]) + 1,
        "days": days,
        "at": dt.datetime.now().strftime("%H:%M"),
        "started_at": dt.datetime.now().isoformat(timespec="seconds"),
        "new": 0,
        "seen_before": 0,
        "earlier_today": 0,
        "errors": [],
        "status": "running",
        "listed": 0,
        "pages": 0,
        "filtered": 0,
        "held_back": 0,
        "retry": {"tried": 0, "queued": 0, "loaded": 0, "gave_up": 0, "still_failing": 0},
        "profile": pipe.profile_name,
    }
    state["runs"].append(run_rec)  # recorded up front, so partial saves keep it
    log.info(
        f"run {run_rec['n']} start{' (dry run)' if ctx.dry_run else ''}: profile {pipe.profile_name} "
        f"({pipe.describe()})"
    )
    started = time.monotonic()

    # live page: today's data file is rewritten as the run goes; only local files change
    live = {"running": True, "phase": "listing", "done": 0, "total": 0, "title_matches": 0, "started": run_rec["at"]}

    def publish(phase=None, quiet_for=90, **fields):
        """Refresh the outputs. quiet_for = seconds until the next update is due;
        the page reports the run as stopped if it hears nothing by then."""
        if phase:
            live["phase"] = phase
            if phase != "waiting":
                live.pop("wait_seconds", None)
        live.update(fields)
        now = time.time()
        live["updated"], live["next_update_by"] = int(now * 1000), int((now + quiet_for) * 1000)
        try:
            return pipe.publish(label, day, state, live)
        except Exception as e:  # a page refresh must never end the run
            log.warning(f"live page update failed: {e}", exc_info=True)

    def save():
        """Persist state now, so a crash or Ctrl-C keeps what was checked."""
        if not ctx.dry_run:
            write_atomic(day_file, json.dumps(state, indent=1))
            write_atomic(seen_file, json.dumps(seen, indent=0))
            write_atomic(retry_file, json.dumps({"jobs": retry}, indent=1))

    def finish():
        run_rec["seconds"] = round(time.monotonic() - started)
        if not ctx.dry_run:
            seen["ids"] = {k: d for k, d in seen["ids"].items() if days_between(d, day) <= forget_after_days}
            seen["texts"] = {
                k: t for k, t in seen.get("texts", {}).items() if days_between(t["day"], day) <= forget_after_days
            }
        save()
        live["running"] = False
        url = publish(run_rec["status"]) or f"{(jobs_dir / 'index.html').as_uri()}#{label}"
        try:  # the .md report last: if it fails, the state and the page are already final
            pipe.finish(label, day, state)
        except Exception as e:
            run_error(run_rec, f"report failed: {e}", e)
        return url

    ctx.on_wait = lambda secs: publish("waiting", quiet_for=secs + 90, wait_seconds=secs)
    ctx.on_error = lambda msg, exc=None: run_error(run_rec, msg, exc)

    page_url = publish("listing", total=max_pages)
    if page_url and not no_open and sys.stderr.isatty() and sys.platform == "darwin":
        subprocess.run(["open", page_url], check=False)  # open now; it fills in as results arrive

    try:
        check_jobs(ctx, pipe, day, state, seen, run_rec, publish, save, days, max_pages, retry)
        run_rec["status"] = "done"
    except BaseException as e:  # Ctrl-C or a crash: keep what was found so far
        run_rec["status"] = "stopped"
        if sys.stderr.isatty():
            sys.stderr.write("\n")
        if not isinstance(e, KeyboardInterrupt):
            run_error(run_rec, f"run crashed: {e}", e)
        page_url = finish()
        print(
            f"run {run_rec['n']} stopped after {run_rec['seconds'] // 60}m{run_rec['seconds'] % 60:02d}s; "
            f"{run_rec['new']} new jobs saved. Unchecked jobs will be checked next run.",
            file=sys.stderr,
        )
        log.info(f"run {run_rec['n']} stopped ({type(e).__name__}) -> {page_url}")
        print(f"Results: {page_url}")
        held.close()
        if isinstance(e, KeyboardInterrupt):
            sys.exit(130)
        raise

    page_url = finish()
    held.close()
    summary = (
        f"run {run_rec['n']} done in {run_rec['seconds'] // 60}m{run_rec['seconds'] % 60:02d}s: "
        f"{run_rec['new']} new this run, {len(state['matches'])} matches today, "
        f"{len(run_rec['errors'])} errors" + retry_summary(run_rec)
    )
    log.info(summary + f" -> {page_url}")
    print(summary, file=sys.stderr)
    if run_rec["errors"]:
        print(f"errors logged to {jobs_dir / 'logs' / 'errors.log'}", file=sys.stderr)
    print(f"Results: {page_url}")
    return page_url


def retry_summary(run):
    """ "; retried 2 (1 loaded, 1 still failing); 1 queued for the next run", or ""."""
    r = run.get("retry") or {}
    parts = [
        f"{r[k]} {label}"
        for k, label in (("loaded", "loaded"), ("still_failing", "still failing"), ("gave_up", "gave up"))
        if r.get(k)
    ]
    out = ""
    if r.get("tried") or r.get("gave_up"):
        out += f"; retried {r.get('tried', 0)}" + (f" ({', '.join(parts)})" if parts else "")
    if r.get("queued"):
        out += f"; {r['queued']} queued for the next run"
    return out


def check_jobs(ctx, pipe, day, state, seen, run, publish, save, days, max_pages, retry=None):
    """List every source, sort into today's state, then open each new US job's
    page: first the jobs whose page failed in an earlier run (the retry list),
    whatever this run's listing window, then the new ones. Calls publish() after
    every page/job and save() after every checked job."""
    retry = {} if retry is None else retry
    run.setdefault("retry", {"tried": 0, "queued": 0, "loaded": 0, "gave_up": 0, "still_failing": 0})
    matched, listed, pages = [], 0, 0
    multi = len(pipe.sources) > 1
    for name, src in pipe.sources.items():
        bar = Progress(f"Listing {name}" if multi else "Listing pages", max_pages)
        page_no = 0
        try:
            for page in src.pages(days, min(max_pages, src.max_pages)):
                page_no = page.number
                bar.set_total(page.total)
                listed += len(page.jobs)
                pages += 1
                for j in page.jobs:
                    j.setdefault("source", name)
                    if not src.filters.workplace_ok(j.get("workplace", "")):
                        run["filtered"] += 1  # the run's workplace filter (e.g. fully remote only)
                        continue
                    verdict = pipe.prefilter(j)
                    if verdict == DROP:
                        continue
                    j["_pre"] = verdict
                    matched.append(j)
                bar.step(f"{len(matched)} title matches")
                publish("listing", done=page.number, total=bar.total, title_matches=len(matched))
        except RateLimited as e:
            run_error(run, f"{name + ': ' if multi else ''}stopped early on listing page {page_no + 1}: {e}")
        except Exception as e:
            run_error(run, f"{name + ': ' if multi else ''}listing page {page_no + 1}: {e}", e)
        bar.close()
    run["listed"], run["pages"] = listed, pages
    log.info(f"listing: {pages} pages, {listed} jobs, {len(matched)} title matches")

    candidates: list[dict] = []
    for j in matched:
        pre = j.pop("_pre", None)
        first = seen["ids"].get(j["id"])
        if first and first < day:
            run["seen_before"] += 1
            continue
        if first == day:
            run["earlier_today"] += 1
            continue
        j["run"] = run["n"]
        # absolute dates (#47): when this run first saw it, and when it was posted
        j["found_at"] = run.get("started_at") or dt.datetime.now().isoformat(timespec="seconds")
        j["posted_at"] = job_dates(j)[0]
        if pre == NON_US:
            state["non_us"][j["id"]] = j
            run["new"] += 1
            seen["ids"][j["id"]] = day
        elif isinstance(pre, tuple) and pre[0] == "reject":
            _, hits, line = pre
            j["check"] = {**empty_check(), "blockers": [(hits, line)], "by_title": True}
            state["rejected"][j["id"]] = j
            run["new"] += 1
            seen["ids"][j["id"]] = day
            log.debug(f"rejected by title ({', '.join(hits)}): {j['title']} — {j['company']}")
        else:
            candidates.append(j)
    # retries first: they count toward max_jobs and go through details() like any job,
    # so the source's pacing, backoff and request cap apply to them too
    retries = due_retries(retry, seen, pipe.sources, day, run)
    listed_ids = {j["id"] for j in candidates}
    retries = [r for r in retries if r["id"] not in listed_ids]  # listed again: checked as a new job
    for r in retries:
        r["run"] = run["n"]
    retry_ids = {r["id"] for r in retries}
    to_check = cap_jobs(retries + candidates, {n: s.filters.max_jobs for n, s in pipe.sources.items()})
    run["held_back"] += len(candidates) - sum(1 for j in to_check if j["id"] not in retry_ids)

    if run["filtered"] or run["held_back"]:
        log.info(f"filters: {run['filtered']} jobs outside the workplace filter, {run['held_back']} over max_jobs")
    log.info(
        f"{len(to_check)} US jobs to check ({len(retry_ids & {j['id'] for j in to_check})} retries); "
        f"{run['seen_before']} shown on earlier days, "
        f"{run['earlier_today']} already in today's report"
    )
    save()
    publish("checking", done=0, total=len(to_check))
    bar = Progress("Job pages", len(to_check))
    for n, j in enumerate(to_check):
        src = pipe.sources[j.get("source") or pipe.default_source]
        if j["id"] in retry:
            run["retry"]["tried"] += 1
        try:
            lines, info = src.details(j)
            j.update(info)
        except RateLimited as e:
            left = to_check[n:]
            if not ctx.dry_run:
                for k in left:  # not attempted: queued without counting an attempt
                    if k["id"] not in retry:
                        run["retry"]["queued"] += 1
                    queue_retry(retry, k, f"not checked: {e}", attempted=False, day=day)
            run_error(run, f"stopped early, {len(left)} jobs left unchecked (they'll be retried next run): {e}")
            save()
            break
        except Exception as e:
            was_retry = j["id"] in retry  # failed before (a retry, or listed again)
            if ctx.dry_run:
                run_error(run, f"{j['url']}: {e}", e, job=j, kind="failed")
            else:
                entry = queue_retry(retry, j, e, day=day)
                if entry["attempts"] >= RETRY_ATTEMPTS:
                    del retry[j["id"]]
                    run["retry"]["gave_up"] += 1
                    run_error(
                        run,
                        f"{j['url']}: {e} (gave up after {entry['attempts']} attempts)",
                        e,
                        job=j,
                        kind="gave_up",
                        attempt=entry["attempts"],
                    )
                else:
                    if was_retry:
                        run["retry"]["still_failing"] += 1
                    else:
                        run["retry"]["queued"] += 1
                    run_error(
                        run,
                        f"{j['url']}: {e} (queued for retry, attempt {entry['attempts']} of {RETRY_ATTEMPTS})",
                        e,
                        job=j,
                        kind="retry",
                        attempt=entry["attempts"],
                    )
            bar.step()
            save()
            publish("checking", done=n + 1)
            continue
        if j["id"] in retry:  # failed in an earlier run, loaded now
            del retry[j["id"]]
            run["retry"]["loaded"] += 1
        if (info or {}).get("locations") and pipe.prefilter(j) == NON_US:
            # the job page listed its places and none is in the US (#19): the listing only
            # said "N Locations"
            state["non_us"][j["id"]] = j
            run["new"] += 1
            seen["ids"][j["id"]] = day
            log.debug(f"outside the US by its places: {j['title']} — {j['company']}")
            bar.step(j["company"])
            save()
            publish("checking", done=n + 1)
            continue
        if not lines:
            log.warning(f"{j['url']}: empty description (layout change?)")
        pipe.run_checks(j, lines)
        note_repost(seen, j, lines, day)
        if not ctx.dry_run and lines:
            j["posting"] = save_posting(ctx.paths.jobs, j, lines, day)
        verdict = "rejected" if j["check"]["blockers"] else "matches"
        state[verdict][j["id"]] = j
        run["new"] += 1
        seen["ids"][j["id"]] = day
        log.debug(f"{'match' if verdict == 'matches' else 'rejected'}: {j['title']} — {j['company']} ({j['url']})")
        bar.step(j["company"])
        save()
        publish("checking", done=n + 1)
    bar.close()


def rebuild(ctx, pipe, day, no_open=False):
    """Redraw a day's outputs from jobs/<day>.json. Jobs keep the verdicts they
    got when checked; only the page (scores, ratings, layoffs, template) is redone."""
    try:
        dt.date.fromisoformat(day)
    except ValueError:
        sys.exit(f"--rebuild wants a day like {dt.date.today().isoformat()}, not {day!r}")
    day_file = ctx.paths.jobs / f"{day}.json"
    if not day_file.exists():
        sys.exit(f"no saved results for {day} ({ctx.paths.shown(day_file)})")
    held = lock(ctx.paths.jobs)
    if held is None:
        sys.exit("a jobwatch run is in progress; its page is already live")
    try:
        try:
            state = load_state(day_file, None, move_aside=False)  # a rebuild never writes it
        except CorruptFile as e:
            sys.exit(f"can't rebuild {day}: {e}")
        if not state or not state.get("runs"):
            sys.exit(f"{ctx.paths.shown(day_file)} has no runs to show")
        url = pipe.publish(day, day, state, None)
    finally:
        held.close()
    print(
        f"rebuilt {day}: {len(state['matches'])} matches, {len(state['rejected'])} rejected, "
        f"{len(state['non_us'])} outside the US",
        file=sys.stderr,
    )
    if url and not no_open and sys.stderr.isatty() and sys.platform == "darwin":
        subprocess.run(["open", url], check=False)
    print(f"Results: {url}")
    return url
