"""Baselines over real local data: every saved posting re-checked, every day's
jobs re-scored with YOUR config (user/toolkit.toml), compared with the last
accepted results in tests/baselines/.

These catch unintended changes when a plugin, the engine, or your settings
change. When a change is intended, review the listed differences, then accept:

    uv run pytest tests/test_baseline.py --update-baselines

Baselines are git-ignored: they're built from saved postings and private files.
Postings added since the baseline are ignored until the next --update-baselines;
removed ones too. Past applications and company signals are left out of the
scores, so updating those files doesn't move the baseline.
"""

import json
from collections import defaultdict
from pathlib import Path

import pytest

from rtk_core.api import Context
from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_jobwatch.engine import Pipeline

ROOT = Path(__file__).resolve().parent.parent
BASELINES = Path(__file__).resolve().parent / "baselines"
PATHS = Paths(repo=ROOT)
JOBS = PATHS.jobs
UNSTABLE = {"applied", "company_signals"}  # read files that change as you use them

pytestmark = pytest.mark.baseline


@pytest.fixture(scope="module")
def pipe():
    if not PATHS.config.exists():
        pytest.skip("no user/toolkit.toml (fresh clone): nothing to compare")
    cfg = Config.load(PATHS.config)
    ctx = Context(PATHS, cfg)
    prof = cfg.profile()
    prof["scorers"] = [s for s in prof["scorers"] if s not in UNSTABLE]
    prof["sources"], prof["outputs"] = [], []
    return Pipeline.from_profile(ctx, prof)


def day_files():
    return sorted(JOBS.glob("????-??-??.json"))


def saved_jobs():
    """Job fields by ID from the day results (newest day wins), so each posting is
    re-checked with the title/workplace/location it had when it was found."""
    jobs = {}
    for f in day_files():
        state = json.loads(f.read_text())
        for bucket in ("matches", "rejected", "non_us"):
            jobs.update(state.get(bucket, {}))
    return jobs


def posting_lines(path):
    """Description lines as the checks saw them: postings store '• ' as '- '."""
    body = path.read_text().partition("\n---\n")[2]
    return [("• " + ln[2:]) if ln.startswith("- ") else ln for ln in body.splitlines() if ln.strip()]


def check_posting(pipe, path, job):
    lines = posting_lines(path)
    j = {"title": job.get("title", ""), "workplace": job.get("workplace", ""), "location": job.get("location", "")}
    pipe.run_checks(j, lines)
    c = j["check"]
    verdict = "rejected" if c["blockers"] else "less" if j.get("less_preferred") else "match"
    return {
        "title": f"{j['title']} — {job.get('company', '')}",
        "verdict": verdict,
        "blockers": sorted({s for hits, *_ in c["blockers"] for s in hits}),
        "warnings": sorted({s for hits, *_ in c["soft"] for s in hits}),
        "flags": c["flags"],
        "required_section": c["has_required_section"],
        "eligibility": (j.get("eligibility") or {}).get("verdict", "not checked"),
    }


def current_postings(pipe):
    jobs = saved_jobs()
    out = {}
    for path in sorted((JOBS / "postings").glob("*.md")):
        job = jobs.get(path.stem)
        if job is None:  # posting without a day entry: use its header
            head = path.read_text().partition("\n---\n")[0].splitlines()
            title, _, company = head[0].lstrip("# ").rpartition(" — ")
            job = {"title": title, "company": company}
        out[path.stem] = check_posting(pipe, path, job)
    return out


def current_scores(pipe):
    out = {}
    for f in day_files():
        state = json.loads(f.read_text())
        day = {}
        for bucket, status in (("matches", None), ("rejected", "rejected"), ("non_us", "non_us")):
            for jid, j in state.get(bucket, {}).items():
                s = status or ("less" if j.get("less_preferred") else "match")
                day[jid] = pipe.view(j, s, False)["score"]
        out[f.stem] = day
    return out


def compare(name, current, update):
    """Write the baseline if asked (or missing); otherwise return the stored one."""
    path = BASELINES / f"{name}.json"
    if update or not path.exists():
        BASELINES.mkdir(exist_ok=True)
        path.write_text(json.dumps(current, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
        pytest.skip(f"wrote baseline {path.relative_to(ROOT)} ({len(current)} entries)")
    return json.loads(path.read_text())


def test_postings_baseline(pipe, update_baselines):
    if not (JOBS / "postings").is_dir():
        pytest.skip("no saved postings (fresh clone): nothing to compare")
    current = current_postings(pipe)
    base = compare("postings", current, update_baselines)
    changes = defaultdict(list)  # "field: before → after" -> [posting titles]
    for jid, before in base.items():
        after = current.get(jid)
        if after is None:
            continue
        for field in ("verdict", "blockers", "warnings", "flags", "required_section", "eligibility"):
            if before.get(field) != after.get(field):
                changes[f"{field}: {before.get(field)} → {after.get(field)}"].append(f"{jid} {after['title']}")
    if changes:
        lines = [f"{len(set(x for v in changes.values() for x in v))} saved postings changed:"]
        for what, who in sorted(changes.items(), key=lambda kv: -len(kv[1])):
            lines.append(f"  {what}  ({len(who)})")
            lines += [f"      {w}" for w in who[:6]] + ([f"      … and {len(who) - 6} more"] if len(who) > 6 else [])
        lines.append("If intended: uv run pytest tests/test_baseline.py --update-baselines")
        pytest.fail("\n".join(lines), pytrace=False)


def test_scores_baseline(pipe, update_baselines):
    if not day_files():
        pytest.skip("no saved day results (fresh clone): nothing to compare")
    current = current_scores(pipe)
    base = compare("scores", current, update_baselines)
    moved = []
    for day, scores in base.items():
        for jid, before in scores.items():
            after = current.get(day, {}).get(jid)
            if after is not None and after != before:
                moved.append((after - before, day, jid, before, after))
    if moved:
        moved.sort(key=lambda m: -abs(m[0]))
        ups = sum(1 for m in moved if m[0] > 0)
        lines = [f"{len(moved)} scores moved ({ups} up, {len(moved) - ups} down). Largest:"]
        lines += [f"  {d} job {jid}: {b} → {a} ({'+' if a > b else ''}{a - b})" for _, d, jid, b, a in moved[:12]]
        lines.append("If intended: uv run pytest tests/test_baseline.py --update-baselines")
        pytest.fail("\n".join(lines), pytrace=False)
