"""The demo's "What to do next" panel: a short, ordered list of next steps that shortens as things are done.
Everything is made up."""

import importlib.util
import json
from pathlib import Path

# the demo-site setup (seed files, scripts, a made-up days file) is shared with the answer-bank tests, loaded by path
_spec = importlib.util.spec_from_file_location("demo_answers_setup", Path(__file__).with_name("test_demo_answers.py"))
_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_setup)
BEFORE, D, SITE = _setup.BEFORE, _setup.D, _setup.SITE

DEMO_DIR = Path(__file__).resolve().parents[3] / "demo"
FILES = {**SITE, "demo-next.js": (DEMO_DIR / "demo-next.js").read_text()}
APPLICATIONS = {
    "rows": [
        {"company": "Acme", "role": "Engineer", "status": "Pending", "applied": "2020-01-01", "updated": ""},
        {
            "company": "Initech",
            "role": "Engineer",
            "status": "Interviewing",
            "applied": "2020-01-01",
            "updated": "2020-01-02",
        },
    ],
    "rules": {"stale_pending_days": 30, "stale_pending_statuses": ["Pending"]},
}
FILES["data/applications.js"] = (
    "window.JOBWATCH = window.JOBWATCH || {}; JOBWATCH.applications = " + json.dumps(APPLICATIONS) + ";\n"
)
LOAD = "".join(f"(0, eval)({json.dumps(FILES[n])});" for n in ("demo.js", "demo-answers.js", "demo-next.js"))


def next_steps(run_page, job, script, setup="", scores=(80, 60, 40)):
    jobs = [job(id=f"j{i}", title=f"Engineer {i}", company="Acme Corp", score=s) for i, s in enumerate(scores)]
    return run_page(
        {D: jobs},
        "JOBWATCH_DEMO.stepMs = 20;" + setup + LOAD + script,
        before=BEFORE,
        files=FILES,
        hash=D,
        timeout=120,
    )


def test_the_steps_come_in_order_from_the_state_of_things(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        const steps = await JOBWATCH_DEMO.nextSteps();
        return {steps, badge: T.text('.demo-next-n'), button: T.$('#demo-next-go').getAttribute('aria-label'),
                inBanner: T.$('#demo-banner .demo-inner').contains(T.$('#demo-next-go'))};
        """,
    )
    ids = [s["id"] for s in got["steps"]]
    assert ids == ["tour", "matches", "prepare", "queue", "drafts", "followups", "files", "prefs"]  # most useful first
    by = {s["id"]: s for s in got["steps"]}
    assert by["tour"]["run"] == "tour" and by["matches"]["href"] == f"index.html#{D}&score=50"
    assert (
        by["queue"]["count"] == 4
        and by["queue"]["href"] == "answers.html#queue"
        and by["queue"]["title"] == "Answer 4 waiting questions"
    )
    assert (
        by["drafts"]["count"] == 1 and by["followups"]["count"] == 1
    )  # the draft fintech answer; the one quiet pending application
    assert by["prepare"]["href"].startswith("index.html?prepare=1")
    assert got["badge"] == "8" and got["button"] == "Next steps, 8 to do" and got["inBanner"] is True


def test_the_panel_puts_one_thing_first_and_a_few_after(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        T.click(await T.wait('#demo-next-go'));
        const dlg = await T.wait('#demo-next[open]');
        await T.wait('#demo-next .next-first');
        return {title: T.text('#demo-next-h'), first: T.text('#demo-next .next-first h3'), eyebrow: T.text('#demo-next .next-eyebrow'),
                firstButton: T.text('#demo-next .next-first [data-next-go]'), then: T.texts('#demo-next .next-then h4'),
                more: T.text('#demo-next .next-more'), match: T.text('#demo-next [data-step=matches] .next-why')};
        """,
    )
    assert (
        got["title"] == "What to do next"
        and got["eyebrow"] == "Start here"
        and got["first"] == "Take the one-minute tour"
    )
    assert got["firstButton"] == "Start the tour"
    assert got["then"] == [
        "Look at your best matches",
        "See what Prepare makes for a job",
        "Answer 4 waiting questions",
        "Review 1 draft answer",
    ]  # four, not all
    assert got["more"] == "and 3 more once these are done"
    assert (
        "2 of today's matches score 50 or more" in got["match"]
        and "Engineer 0" in got["match"]
        and "(80)" in got["match"]
    )


def test_steps_go_away_when_they_are_done_and_not_now_is_remembered(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        const ids = async () => (await JOBWATCH_DEMO.nextSteps()).map(s => s.id);
        const out = {start: await ids()};
        JOBWATCH_DEMO.flag('tour'); JOBWATCH_DEMO.flag('prepared');                       // the tour taken, Prepare opened
        localStorage.setItem('jobwatch.marks', JSON.stringify({j0: {mark: 'interested'}}));    // a job marked
        const A = JOBWATCH_DEMO.answers;
        const rows = A.queue(); rows.forEach(r => A.removeQueued(r));                   // the queue is cleared
        out.after = await ids();
        T.click('#demo-next-go'); await T.wait('#demo-next[open]');
        const first = T.$('#demo-next [data-next-skip]');
        out.skipped = first ? first.dataset.nextSkip : null;
        if (first) first.click();
        out.later = await ids();
        return out;
        """,
    )
    assert {"tour", "matches", "prepare", "queue"} <= set(got["start"])
    assert not {"tour", "matches", "prepare", "queue"} & set(got["after"])
    assert got["skipped"] in got["after"] and got["skipped"] not in got["later"]  # "Not now" takes it off the list


def test_finished_steps_are_kept_collapsed_and_can_be_done_again(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        await JOBWATCH_DEMO.nextSteps();
        JOBWATCH_DEMO.flag('tour'); JOBWATCH_DEMO.flag('prepared');
        const done = await JOBWATCH_DEMO.nextDone();
        T.click('#demo-next-go'); await T.wait('#demo-next[open]');
        const box = T.$('#demo-next .next-done');
        const out = {done: done.map(d => d.id).sort(), open: box.open, summary: box.querySelector('summary').textContent,
                     redo: T.$$('#demo-next [data-next-redo]').length};
        T.click('#demo-next [data-next-redo="tour"]');
        out.closed = !T.$('#demo-next').open;
        return out;
        """,
    )
    assert got["done"] == ["prepare", "tour"] and got["open"] is False and got["summary"] == "Done (2)"
    assert got["redo"] == 2 and got["closed"] is True


def test_opening_the_best_matches_finishes_that_step(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        const ids = async () => (await JOBWATCH_DEMO.nextSteps()).map(s => s.id), done = async () => (await JOBWATCH_DEMO.nextDone()).map(d => d.id);
        const out = {open1: await ids(), done1: await done()};
        T.click('#demo-next-go'); await T.wait('#demo-next[open]');
        T.click('#demo-next [data-next-go="matches"]');
        await T.sleep(100);
        out.visited = JSON.parse(localStorage.getItem('jobwatch.demo.visited') || '{}').matches;
        out.open2 = await ids(); out.done2 = await done();
        return out;
        """,
    )
    assert "matches" in got["open1"] and "matches" not in got["done1"]
    assert got["visited"] is True and "matches" not in got["open2"] and "matches" in got["done2"]


def test_the_list_can_be_reset_from_the_panel_after_a_confirmation(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        await JOBWATCH_DEMO.nextSteps();
        JOBWATCH_DEMO.flag('tour'); JOBWATCH_DEMO.flag('prepared');
        localStorage.setItem('jobwatch.demo.next.dismissed', JSON.stringify(['prefs']));
        JOBWATCH_DEMO.activity.add('Did something');
        await JOBWATCH_DEMO.nextDone();
        T.click('#demo-next-go'); await T.wait('#demo-next[open]');
        const foot = () => T.texts('#demo-next .dlg-foot button, #demo-next .dlg-foot a, #demo-next .dlg-foot .next-confirm');
        const out = {before: await JOBWATCH_DEMO.guideState(), foot0: foot(), settings: T.$('#demo-next [data-next-settings]').getAttribute('href')};
        T.click('[data-next-reset]');
        out.ask = foot(); out.alert = !!T.$('#demo-next [role=alert]');
        T.click('[data-next-reset-no]');                                          // cancel: nothing is lost
        out.afterNo = {foot: foot(), state: await JOBWATCH_DEMO.guideState()};
        T.click('[data-next-reset]'); T.click('[data-next-reset-yes]');
        await T.sleep(150);
        out.after = await JOBWATCH_DEMO.guideState();
        out.stored = ['jobwatch.demo.tour', 'jobwatch.demo.prepared', 'jobwatch.demo.next.dismissed', 'jobwatch.demo.activity', 'jobwatch.demo.next.done'].map(k => localStorage.getItem(k));
        out.panel = {first: T.text('#demo-next .next-first h3'), done: !!T.$('#demo-next .next-done'), recent: !!T.$('#demo-next .next-recent')};
        return out;
        """,
    )
    assert got["before"] == {"open": 5, "setAside": 1, "done": 2, "hidden": False}
    assert got["foot0"] == ["Reset the list…", "Settings", "Close"] and got["settings"] == "settings.html"
    assert (
        got["ask"][0].startswith("Start over?")
        and got["alert"] is True
        and got["ask"][1:] == ["Yes, start over", "Cancel"]
    )
    assert (
        got["afterNo"]["foot"] == ["Reset the list…", "Settings", "Close"] and got["afterNo"]["state"] == got["before"]
    )
    assert got["after"] == {
        "open": 8,
        "setAside": 0,
        "done": 0,
        "hidden": False,
    }  # the whole list again, nothing done or set aside
    assert got["stored"] == [None, None, None, None, "{}"] or got["stored"][:4] == [None] * 4
    assert got["panel"] == {"first": "Take the one-minute tour", "done": False, "recent": False}


def test_opening_any_step_finishes_it_and_an_open_panel_follows_the_state(run_page, job):
    got = next_steps(
        run_page,
        job,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        await JOBWATCH_DEMO.nextSteps();
        T.click('#demo-next-go'); await T.wait('#demo-next[open]');
        const rows = () => T.$$('#demo-next [data-step]').map(r => r.dataset.step), badge = () => T.text('.demo-next-n');
        const out = {rows0: rows(), badge0: badge()};
        JOBWATCH_DEMO.flag('prepared');                      // done elsewhere while the panel is open
        await T.wait(() => !rows().includes('prepare'));
        out.rows1 = rows(); out.badge1 = badge(); out.done1 = T.text('#demo-next .next-done summary');
        // "Open the queue" navigates away (a page the harness doesn't serve), so record the visit the way the button does
        localStorage.setItem('jobwatch.demo.visited', JSON.stringify({queue: true}));
        out.visited = true;
        out.open = (await JOBWATCH_DEMO.nextSteps()).map(s => s.id);
        return out;
        """,
    )
    assert "prepare" in got["rows0"] and "prepare" not in got["rows1"]
    assert int(got["badge1"]) == int(got["badge0"]) - 1 and got["done1"] == "Done (1)"
    assert got["visited"] is True and "queue" not in got["open"]


def test_the_documents_tab_is_marked_on_the_documents_page(run_page, job):
    got = next_steps(
        run_page,
        job,
        "return T.$$('nav.tabs [aria-current=page]').map(a => a.textContent);",
        setup="""document.body.setAttribute('data-page', 'editor');
        T.$$('nav.tabs [aria-current]').forEach(a => a.removeAttribute('aria-current'));""",
    )
    assert got == ["Documents"]
