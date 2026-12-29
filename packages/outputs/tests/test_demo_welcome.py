"""The demo's welcome dialog (first visit, replay from Settings) and its engineering page. Everything is made up."""

import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("demo_answers_setup", Path(__file__).with_name("test_demo_answers.py"))
_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_setup)
BEFORE, D, SITE, build = _setup.BEFORE, _setup.D, _setup.SITE, _setup.build

DEMO_DIR = Path(__file__).resolve().parents[3] / "demo"
WELCOME = json.dumps((DEMO_DIR / "demo-welcome.js").read_text())
VIEWER = (DEMO_DIR.parent / "packages" / "outputs" / "src" / "rtk_outputs" / "viewer.html").read_text()
VIEWER_WITH_DEMO_CSS = VIEWER.replace("</head>", '<link rel="stylesheet" href="demo.css">\n</head>', 1)
LOAD = f"(0, eval)({json.dumps(SITE['demo.js'])}); (0, eval)({WELCOME});"


def results(run_page, job, script, before="", **kw):
    return run_page({D: [job(id="a")]}, before + LOAD + script, hash=D, timeout=120, **kw)


def test_the_welcome_opens_on_the_first_visit_only(run_page, job):
    got = results(
        run_page,
        job,
        """
        const dlg = T.$('#demo-welcome');
        const out = {open: dlg.open, focus: document.activeElement.id, steps: T.texts('.wm-dot'),
                     dev: dlg.querySelector('.wm-dev a').getAttribute('href')};
        T.click('#wm-go');
        await T.sleep(50);
        out.closed = !T.$('#demo-welcome'); out.seen = localStorage.getItem('jobwatch.demo.welcomed');
        (0, eval)("""
        + WELCOME
        + """);
        out.again = !!T.$('#demo-welcome');
        JOBWATCH_DEMO.showWelcome(); JOBWATCH_DEMO.showWelcome();
        out.asked = T.$$('#demo-welcome').length;
        return out;
        """,
    )
    assert got == {
        "open": True,
        "focus": "wm-go",
        "steps": [
            "Find",
            "Filter",
            "Score",
            "Your AI",
            "Prepare",
            "Track",
            "Interview prep",
            "Insights",
            "Inbox",
            "Alerts",
            "Local AI",
        ],
        "dev": "engineering.html",
        "closed": True,
        "seen": "true",
        "again": False,
        "asked": 1,
    }


def test_the_walkthrough_plays_pauses_and_steps(run_page, job):
    got = results(
        run_page,
        job,
        """
        const title = () => T.text('.wm-title'), current = () => T.text('.wm-dot[aria-current=step]');
        const out = {first: current(), play: T.text('#wm-play'), back: T.$('#wm-prev').disabled};
        await T.sleep(450);
        out.advanced = current() !== 'Find';
        T.click('#wm-play');
        const at = title();
        await T.sleep(900);
        out.paused = title() === at && T.text('#wm-play') === 'Play';
        T.$$('.wm-dot')[1].click(); T.click('#wm-next');
        out.next = current();
        T.$$('.wm-dot')[10].click();
        out.last = {name: current(), next: T.$('#wm-next').disabled, play: T.text('#wm-play')};
        T.click('#wm-play');
        out.replayed = current();
        await T.sleep(4500);
        out.end = {name: current(), play: T.text('#wm-play')};
        return out;
        """,
        before="window.JOBWATCH_DEMO = {welcomeMs: 300};",
    )
    assert got["first"] == "Find" and got["play"] == "Pause" and got["back"] is True
    assert got["advanced"] and got["paused"] and got["next"] == "Score"
    assert got["last"] == {"name": "Local AI", "next": True, "play": "Replay"}
    assert got["replayed"] == "Find" and got["end"] == {"name": "Local AI", "play": "Replay"}  # once, no loop


def test_every_scene_draws_and_unbuilt_ones_say_so(run_page, job):
    got = results(
        run_page,
        job,
        """
        return T.$$('.wm-dot').map(d => { d.click(); return [d.textContent, !!T.$('.wm-scene'), T.text('.wm-soon'),
          T.text('.wm-title').startsWith('Coming later')]; });
        """,
    )
    assert all(drawn for _, drawn, _, _ in got)
    later = {name: badge for name, _, badge, titled in got if badge and titled}
    assert later == {
        name: f"Preview · not built yet · {issue}"
        for name, issue in [
            ("Interview prep", "#114"),
            ("Insights", "#31"),
            ("Inbox", "#115"),
            ("Alerts", "#110"),
            ("Local AI", "#116"),
        ]
    }
    assert [name for name, _, badge, titled in got if badge or titled] == list(later)  # nothing built is marked


def test_the_tour_can_be_started_from_the_welcome(run_page, job):
    got = results(
        run_page,
        job,
        """
        T.click('#wm-tour');
        const card = await T.wait('#demo-tour-card');
        return {welcome: !!T.$('#demo-welcome'), tour: !!card};
        """,
    )
    assert got == {"welcome": False, "tour": True}


def test_the_welcome_has_no_serious_accessibility_findings(run_page, job):
    got = results(
        run_page,
        job,
        """
        T.click('#wm-play');
        await T.sleep(3000);
        return T.axe(T.$('#demo-welcome'));
        """,
        axe=True,
    )
    assert got == []


def test_settings_shows_the_welcome_again(run_page):
    names = ("demo-next.js", "demo-settings-page.js", "demo-welcome.js")
    got = run_page(
        {D: []},
        """
        const out = {first: !!T.$('#demo-welcome')};
        if (out.first) T.click('#wm-go');
        T.click('#set-welcome');  // at once: before the dialog's close event has arrived
        out.again = T.$('#demo-welcome').open;
        out.eng = T.$('[data-set=welcome] a').getAttribute('href');
        return out;
        """,
        html=build.inject((DEMO_DIR / "settings.html").read_text()),
        page="settings.html",
        before=BEFORE,
        files={**SITE, **{n: (DEMO_DIR / n).read_text() for n in names}},
        ready="#set-main .set-card[data-set=data]",
        hash=D,
        timeout=120,
    )
    assert got == {"first": True, "again": True, "eng": "engineering.html"}


def test_the_engineering_page_reads_well_in_both_themes(run_page):
    for scheme in ("light", "dark"):
        got = run_page(
            {D: []},
            """
            return {h2: T.texts('h2'), flows: T.$$('ol.flow').length,
                    wide: document.documentElement.scrollWidth <= innerWidth, axe: await T.axe(document)};
            """,
            html=(DEMO_DIR / "engineering.html").read_text(),
            page="engineering.html",
            ready="#eng-main",
            scheme=scheme,
            axe=True,
            window=(520, 900),
            timeout=120,
        )
        assert got["h2"] == ["Architecture", "Workflows", "Tech and safeguards", "Coming next"]
        assert got["flows"] == 7 and got["wide"] is True and got["axe"] == []


@pytest.mark.parametrize("size", [(1280, 800), (1280, 650)])  # a tablet in landscape, with and without its bars
def test_the_welcome_fits_a_landscape_screen(run_page, job, size):
    got = results(
        run_page,
        job,
        """
        const dlg = T.$('#demo-welcome'), box = dlg.getBoundingClientRect(), foot = T.$('#demo-welcome .dlg-foot').getBoundingClientRect();
        const body = T.$('#demo-welcome .dlg-body');
        return {inside: box.top >= 0 && box.bottom <= innerHeight && foot.bottom <= innerHeight,
                extra: body.scrollHeight - body.clientHeight};
        """,
        window=size,
        files={"demo.css": (DEMO_DIR / "demo.css").read_text()},
        html=VIEWER_WITH_DEMO_CSS,
    )
    assert got["inside"], got  # header and buttons always on screen
    assert got["extra"] <= 1 or size[1] < 800, got  # nothing to scroll, unless the screen is very short
