"""Results page: saved views (#55), compare (#56), live-run alerts (#57). Made-up jobs only."""

import json
import time

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"


def seed(key, value):
    return f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(value))});"


# ---------------------------------------------------------------- saved views
def test_views_save_apply_rename_reorder_delete(run_page, job):
    got = run_page(
        {DAY: [job(id="a", score=80), job(id="b", score=50, workplace="Hybrid")]},
        """
        T.type("#f-score", "70");
        T.click("#openviews");
        T.type("#viewname", "Strong");
        T.click("#saveview");
        T.$("#f-remote").checked = true; T.$("#f-remote").dispatchEvent(new Event("input", {bubbles: true}));
        T.type("#viewname", "Remote");
        T.click("#saveview");
        const saved = T.ls("jobwatch.views");
        resetAll();
        const reset = {score: F.score, remote: F.remote, button: T.text("#openviews")};
        T.click('[data-view="Strong"] [data-act=apply]');
        const applied = {score: F.score, remote: F.remote, hash: location.hash, button: T.text("#openviews"),
                         open: T.$("#viewsdlg").open, ids: T.ids()};
        T.click("#openviews");
        T.click('[data-view="Remote"] [data-act=up]');
        const order = T.ls("jobwatch.views").map(v => v.name);
        const inp = T.$('[data-view="Remote"] input[type=text]');
        inp.value = "Remote only"; inp.dispatchEvent(new Event("change"));
        T.click('[data-view="Strong"] [data-act=delete]');
        return {saved, reset, applied, order, final: T.ls("jobwatch.views").map(v => v.name)};
        """,
    )
    assert [v["name"] for v in got["saved"]] == ["Strong", "Remote"]
    assert got["saved"][0]["qs"] == "score=70"
    assert "remote=1" in got["saved"][1]["qs"] and "score=70" in got["saved"][1]["qs"]
    assert got["reset"] == {"score": 0, "remote": False, "button": "Views"}
    a = got["applied"]
    assert a["score"] == 70 and a["remote"] is False and a["open"] is False
    assert a["hash"] == f"#{DAY}&score=70" and a["button"] == "View: Strong"
    assert a["ids"] == ["a"]
    assert got["order"] == ["Remote", "Strong"]
    assert got["final"] == ["Remote only"]


def test_default_view_opens_the_page_but_a_url_wins(run_page, job):
    views = [{"name": "Remote", "qs": "remote=1", "default": True}, {"name": "Strong", "qs": "score=70"}]
    days = {DAY: [job(id="a")]}
    script = "return {score: F.score, remote: F.remote, button: T.text('#openviews')};"
    plain = run_page(days, script, before=seed("jobwatch.views", views))
    assert plain == {"score": 0, "remote": True, "button": "View: Remote"}
    # an old link with filters in it keeps working and ignores the default view
    linked = run_page(days, script, before=seed("jobwatch.views", views), hash=f"{DAY}&score=60")
    assert linked == {"score": 60, "remote": False, "button": "Views"}
    # choosing another default in the dialog
    chosen = run_page(
        days,
        """T.click("#openviews"); T.click('[data-view="Strong"] [data-act=default]');
           return T.ls("jobwatch.views").map(v => [v.name, !!v.default]);""",
        before=seed("jobwatch.views", views),
    )
    assert chosen == [["Remote", False], ["Strong", True]]


# -------------------------------------------------------------------- compare
def test_compare_two_jobs_side_by_side(run_page, job):
    a = job(
        id="a",
        title="Staff Engineer",
        salary="$150K-$180K",
        salary_low=150000,
        salary_high=180000,
        score=70,
        score_why=["+30 your stack in the posting: React", "−10 applied before (Jan 2025, Rejected)"],
        applied={
            "current": False,
            "name": "Acme Corp",
            "when": "Jan 2025",
            "status": "Rejected",
            "count": 1,
            "history": ["Jan 2025 · Engineer · Rejected"],
            "this_job": False,
        },
        signals={
            "ratings": [
                {
                    "source": "SiteA",
                    "rating": 4.2,
                    "reviews": 300,
                    "checked": "Jan 2026",
                    "stale": False,
                    "low": False,
                    "url": "https://example.com/r",
                    "notes": "",
                }
            ],
            "layoffs": None,
        },
    )
    b = job(
        id="b",
        title="Frontend Engineer",
        company="Globex",
        score=60,
        my_skills=[],
        skills=[],
        workplace="Remote",
        level="",
        posted="",
    )
    c, d = job(id="c", company="Initech", score=40), job(id="d", company="Umbrella", score=30)
    got = run_page(
        {DAY: [a, b, c, d]},
        """
        const pick = id => T.$(`#main .card[data-id="${id}"] .cmp`).click();
        pick("a");
        const one = {bar: T.text("#cmpcount"), disabled: T.$("#cmpopen").disabled};
        pick("b");
        T.click("#cmpopen");
        const rows = Object.fromEntries(T.$$("#cmpbody tbody tr").map(tr =>
          [tr.dataset.row, {diff: tr.classList.contains("diff"), cells: [...tr.querySelectorAll("td")].map(td => td.textContent.trim())}]));
        const heads = T.$$("#cmpbody thead th[data-id]").map(th => th.dataset.id);
        const focusInside = T.$("#cmpdlg").contains(document.activeElement);
        T.$("#cmpdlg").close();
        pick("c"); pick("d");
        const capped = {n: COMPARE.size, toast: T.text("#toastmsg")};
        T.click("#cmpclear");
        return {one, rows, heads, focusInside, capped, cleared: T.$("#comparebar").classList.contains("hidden")};
        """,
    )
    assert got["one"]["disabled"] is True and "pick another" in got["one"]["bar"]
    assert got["heads"] == ["a", "b"]
    r = got["rows"]
    assert r["Score"] == {"diff": True, "cells": ["70", "60"]}
    assert r["Salary"]["cells"] == ["$150K-$180K", "not given"] and r["Salary"]["diff"]
    assert r["What took points off"]["cells"] == ["−10 applied before (Jan 2025, Rejected)", "nothing"]
    assert r["Your stack in it"]["cells"][1] == "none of yours named"
    assert r["Workplace"] == {"diff": False, "cells": ["Remote", "Remote"]}
    assert r["Level"]["cells"] == ["Senior", "not given"]
    assert r["Posted"]["cells"] == ["1 Hours Ago", "not given"]  # the harness job()'s posted text
    assert r["Company rating"]["cells"][0].startswith("4.2 overall") and r["Company rating"]["cells"][1] == "not given"
    assert r["Applied before"]["cells"] == ["Jan 2025 · Engineer · Rejected", "No"]
    assert r["Found"]["cells"] == [DAY, DAY] and not r["Found"]["diff"]
    assert got["focusInside"] is True
    assert got["capped"]["n"] == 3 and "up to 3" in got["capped"]["toast"]
    assert got["cleared"] is True


# ---------------------------------------------------------------- live alerts
def live_day(jobs):
    now = int(time.time() * 1000)
    live = {
        "running": True,
        "phase": "checking",
        "done": 1,
        "total": 5,
        "title_matches": 5,
        "started": "09:00",
        "updated": now,
        "next_update_by": now + 3_600_000,
    }
    runs = [
        {
            "at": "09:00",
            "days": 1,
            "pages": 1,
            "listed": 5,
            "seconds": None,
            "new": 0,
            "seen_before": 0,
            "status": "running",
        }
    ]
    return {DAY: {"day": DAY, "jobs": jobs, "runs": runs, "errors": [], "live": live}}


# Two simulated updates of the day file: first a high and a low scorer, then another high one.
LIVE_SCRIPT = """
const d = "__DAY__", base = JOBWATCH[d];
const mk = (id, score, status = "match") => ({...base.jobs[0], id, title: "Job " + id, score, status});
loadScript = async () => {};  // the "file" is whatever JOBWATCH holds
JOBWATCH[d] = {...base, jobs: [...base.jobs, mk("hi1", 85), mk("lo1", 50), mk("rej", 95, "rejected")],
               live: {...base.live, updated: base.live.updated + 1}};
await poll();
const first = {title: document.title, toast: T.text("#toastmsg")};
JOBWATCH[d] = {...JOBWATCH[d], jobs: [...JOBWATCH[d].jobs, mk("hi2", 90)], live: {...base.live, updated: base.live.updated + 2}};
await poll();
return {first, title: document.title, toast: T.text("#toastmsg"), alerted: [...ALERTED], notes: T.notes || null};
""".replace("__DAY__", DAY)


def test_live_alerts_fall_back_to_toast_and_title(run_page, job):
    got = run_page(
        live_day([job(id="old", score=99)]),
        LIVE_SCRIPT,
        before=seed("jobwatch.alerts", {"on": True, "min": 70})
        + 'Object.defineProperty(window, "Notification", {value: undefined, configurable: true});',
    )
    assert got["alerted"] == ["hi1", "hi2"]  # once each; not the low scorer, the rejected one or the card already there
    assert got["first"]["title"].startswith("(1) ") and "Job hi1" in got["first"]["toast"]
    assert got["title"].startswith("(2) ") and "Job hi2" in got["toast"]


def test_live_alerts_use_notifications_when_allowed(run_page, job):
    stub = """T.notes = [];
      Object.defineProperty(window, "Notification", {configurable: true, value: class {
        constructor(title, opts) { T.notes.push([title, opts.body, !!opts.silent]); }
        static get permission() { return "granted"; } }});"""
    got = run_page(
        live_day([job(id="old", score=99)]), LIVE_SCRIPT, before=seed("jobwatch.alerts", {"on": True, "min": 80}) + stub
    )
    assert got["notes"] == [["★ 85 · Job hi1", "Acme Corp", True], ["★ 90 · Job hi2", "Acme Corp", True]]
    assert not got["title"].startswith("(")


def test_live_alerts_off_by_default_and_never_on_reload(run_page, job):
    off = run_page(
        live_day([job(id="old", score=99)]),
        LIVE_SCRIPT,
        before='Object.defineProperty(window, "Notification", {value: undefined, configurable: true});',
    )
    assert off["alerted"] == [] and not off["title"].startswith("(")
    # a reload of a page whose high scorers are already there alerts nothing
    reload = run_page(
        live_day([job(id="hi1", score=85), job(id="hi2", score=90)]),
        "await poll(); return {alerted: [...ALERTED], title: document.title, checked: T.$('#a-on').checked};",
        before=seed("jobwatch.alerts", {"on": True, "min": 70})
        + 'Object.defineProperty(window, "Notification", {value: undefined, configurable: true});',
    )
    assert reload == {"alerted": [], "title": f"Job matches · {DAY} · by posting date", "checked": True}


def test_views_dialog_never_shows_the_word_null(run_page, job):
    """replaceChildren() turns a null argument into the text "null": the dialog is empty-state safe."""
    got = run_page(
        {DAY: [job(id="a")]},
        """
        T.click('#openviews');
        const empty = T.text('#viewlist');
        T.$('#viewname').value = 'Mine';
        T.click('#saveview');
        await T.sleep(50);
        return {empty, saved: T.text('#viewlist')};
        """,
        hash=DAY,
    )
    assert got["empty"] == "No saved views yet."
    assert "null" not in got["saved"] and "Open the page with" in got["saved"]


def test_all_filtered_message_never_shows_the_word_null(run_page, job):
    got = run_page(
        {DAY: [job(id="a", score=40)]},
        "return T.text('#allhidden');",
        hash=f"{DAY}&score=90",
    )
    assert got.startswith("Your filters hide all 1 job on this day.") and "null" not in got
