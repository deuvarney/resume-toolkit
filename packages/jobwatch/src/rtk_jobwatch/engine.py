"""The job watcher engine. A *profile* (user/toolkit.toml) picks the plugins:

    sources  find jobs          (e.g. builtin, boards)
    checks   decide about them  (title, us_location, stack, eligibility)
    scorers  build the 0-100 fit score and annotate cards
    outputs  show the results   (viewer, report)

The engine owns everything between them: dedupe (seen.json, by job ID), the
day's merged state (repeat-safe), saved postings, live progress, Ctrl-C/crash
recovery, and the run lock. It never talks to a website itself.
"""

import datetime as dt
import fcntl
import json
import logging
import logging.handlers
import re
import subprocess
import sys
import time
import urllib.error
from typing import Any

from rtk_core.api import DROP, NON_US, RateLimited, empty_check
from rtk_core.plugins import create
from rtk_core.util import age_minutes, days_between, load_json, salary_range, skill_list, write_atomic

log = logging.getLogger("jobwatch")
EMPTY_STATE: dict[str, Any] = {"matches": {}, "rejected": {}, "non_us": {}, "runs": []}


# ----------------------------------------------------------------------- pipeline
class Pipeline:
    """The plugins one run uses, in profile order."""

    def __init__(self, sources, checks, scorers, outputs, profile_name="custom", jobs_dir=None):
        self.sources = {s.name: s for s in sources}
        self.checks, self.scorers, self.outputs = list(checks), list(scorers), list(outputs)
        self.profile_name, self.jobs_dir = profile_name, jobs_dir

    @classmethod
    def from_profile(cls, ctx, profile):
        make = lambda kind, key: [create(kind, n, ctx) for n in profile.get(key, [])]  # noqa: E731
        return cls(
            make("source", "sources"),
            make("check", "checks"),
            make("scorer", "scorers"),
            make("output", "outputs"),
            profile.get("name", "custom"),
            ctx.paths.jobs,
        )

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
        v["source"] = j.get("source", "builtin")
        v["industries"] = j.get("industries", [])
        v["hq"], v["employees"] = j.get("hq", ""), j.get("employees")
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
        )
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
        if status == "rejected":
            v["blockers"] = sorted({h for hs, *_ in r["blockers"] for h in hs})
            v["blocker_line"] = r["blockers"][0][1]
        return v

    def views(self, state):
        runs = state["runs"]
        last_n = runs[-1]["n"] if runs else 0
        fresh = lambda j: len(runs) > 1 and j.get("run") == last_n  # noqa: E731
        out = (
            [self.view(j, "less" if j.get("less_preferred") else "match", fresh(j)) for j in state["matches"].values()]
            + [self.view(j, "rejected", fresh(j)) for j in state["rejected"].values()]
            + [self.view(j, "non_us", fresh(j)) for j in state["non_us"].values()]
        )
        link_across_sources(out)
        return out

    def publish(self, label, day, state, live):
        views, url = self.views(state), None
        for o in self.outputs:
            url = o.publish(label, day, state, views, live) or url
        return url

    def finish(self, label, day, state):
        views = self.views(state)
        for o in self.outputs:
            o.finish(label, day, state, views)


def _norm(s):
    s = re.sub(r"\b(inc|llc|ltd|corp|corporation|co|company)\b", " ", (s or "").lower())
    return " ".join(re.findall(r"[a-z0-9]+", s))


def link_across_sources(views):
    """The same posting found by two sources (e.g. Built In and the company's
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


def run_error(run, msg, exc=None):
    """Record an error on the day's page and in errors.log (with traceback)."""
    run["errors"].append(f"{run['at']}: {msg}")
    if exc is not None and not isinstance(exc, (RateLimited, urllib.error.HTTPError)):
        log.error(msg, exc_info=exc)
    else:
        log.error(msg)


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
    day_file, seen_file = jobs_dir / f"{day}.json", jobs_dir / "seen.json"
    if ctx.dry_run:
        seen: dict[str, Any] = {"ids": {}}
        state = json.loads(json.dumps(EMPTY_STATE))
    else:
        seen = load_json(seen_file, {"ids": {}})
        seen = {"ids": seen.get("ids", seen)}  # drops the retired title-based "keys"
        state = load_json(day_file, json.loads(json.dumps(EMPTY_STATE)))

    label = "dry-run" if ctx.dry_run else day
    run_rec = {
        "n": len(state["runs"]) + 1,
        "days": days,
        "at": dt.datetime.now().strftime("%H:%M"),
        "new": 0,
        "seen_before": 0,
        "earlier_today": 0,
        "errors": [],
        "status": "running",
        "listed": 0,
        "pages": 0,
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

    def finish():
        run_rec["seconds"] = round(time.monotonic() - started)
        if not ctx.dry_run:
            seen["ids"] = {k: d for k, d in seen["ids"].items() if days_between(d, day) <= forget_after_days}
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
        check_jobs(ctx, pipe, day, state, seen, run_rec, publish, save, days, max_pages)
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
        f"{len(run_rec['errors'])} errors"
    )
    log.info(summary + f" -> {page_url}")
    print(summary, file=sys.stderr)
    if run_rec["errors"]:
        print(f"errors logged to {jobs_dir / 'logs' / 'errors.log'}", file=sys.stderr)
    print(f"Results: {page_url}")
    return page_url


def check_jobs(ctx, pipe, day, state, seen, run, publish, save, days, max_pages):
    """List every source, sort into today's state, then open each new US job's
    page. Calls publish() after every page/job and save() after every checked job."""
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

    to_check = []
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
            to_check.append(j)

    log.info(
        f"{len(to_check)} new US jobs to check; {run['seen_before']} shown on earlier days, "
        f"{run['earlier_today']} already in today's report"
    )
    save()
    publish("checking", done=0, total=len(to_check))
    bar = Progress("Job pages", len(to_check))
    for n, j in enumerate(to_check):
        src = pipe.sources[j.get("source", "builtin")]
        try:
            lines, info = src.details(j)
            j.update(info)
        except RateLimited as e:
            run_error(run, f"stopped early, {len(to_check) - n} jobs left unchecked (they'll be retried next run): {e}")
            break
        except Exception as e:
            run_error(run, f"{j['url']}: {e} (will retry next run)", e)
            bar.step()
            publish("checking", done=n + 1)
            continue
        if not lines:
            log.warning(f"{j['url']}: empty description (layout change?)")
        pipe.run_checks(j, lines)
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
        state = load_json(day_file, None)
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
