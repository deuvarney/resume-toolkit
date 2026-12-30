"""The demo's Settings page and the gear button: the theme switch lives there, the Next steps guide can be hidden or reset, and
everything the visitor changed can be cleared. Everything is made up."""

import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("demo_answers_setup", Path(__file__).with_name("test_demo_answers.py"))
_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_setup)
BEFORE, D, SITE, build = _setup.BEFORE, _setup.D, _setup.SITE, _setup.build

DEMO_DIR = Path(__file__).resolve().parents[3] / "demo"
FILES = {**SITE, **{n: (DEMO_DIR / n).read_text() for n in ("demo-next.js", "demo-settings-page.js")}}
SETTINGS_HTML = build.inject((DEMO_DIR / "settings.html").read_text())


def settings_page(run_page, script, **kw):
    return run_page({D: []}, "JOBWATCH_DEMO.goHome = () => { window.__home = true; };" + script, html=SETTINGS_HTML, page="settings.html", before=BEFORE,
                    files=FILES, ready="#set-main .set-card[data-set=data]", hash=D, timeout=120, **kw)  # fmt: skip


def test_the_theme_switch_lives_on_the_settings_page(run_page):
    got = settings_page(
        run_page,
        """
        return {radios: T.$$('[data-theme-switch] input[name=rtk-theme]').map(r => r.value + (r.checked ? '*' : '')),
                cards: T.$$('#set-main .set-card').map(c => c.dataset.set), gear: T.$('.demo-gear').getAttribute('aria-current'),
                tabs: T.texts('nav.tabs .tab')};
        """,
    )
    assert got["radios"] == ["system", "light*", "dark"]  # the demo opens in light
    assert got["cards"] == ["appearance", "welcome", "whatsnew", "next", "data"] and got["gear"] == "page"
    assert got["tabs"] == ["Jobs", "Applications", "Files", "Answers", "Documents", "Profiles"]


def test_the_other_pages_get_a_gear_instead_of_the_theme_switch(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        "(0, eval)("
        + json.dumps(SITE["demo.js"])
        + ");"
        + """
        await T.wait('#demo-banner');
        return {switches: T.$$('[data-theme-switch]').length, gear: T.$$('.demo-gear').map(g => g.getAttribute('href') + '|' + g.getAttribute('aria-label')),
                inBar: !!T.$('.topbar .demo-gear')};
        """,
        hash=D,
    )
    assert got == {"switches": 0, "gear": ["settings.html|Settings"], "inBar": True}


def test_the_next_steps_button_can_be_hidden_and_shown(run_page):
    got = settings_page(
        run_page,
        """
        await T.wait('#demo-next-go');
        const box = T.$('#set-next-show');
        const out = {checked: box.checked, shown: !T.$('#demo-next-go').hidden};
        box.checked = false; box.dispatchEvent(new Event('change', {bubbles: true}));
        out.hidden = T.$('#demo-next-go').hidden; out.stored = localStorage.getItem('jobwatch.demo.next.hidden');
        out.state = await JOBWATCH_DEMO.guideState();
        box.checked = true; box.dispatchEvent(new Event('change', {bubbles: true}));
        out.again = !T.$('#demo-next-go').hidden; out.stored2 = localStorage.getItem('jobwatch.demo.next.hidden');
        return out;
        """,
    )
    assert got["checked"] is True and got["shown"] is True and got["hidden"] is True and got["stored"] == "true"
    assert got["state"]["hidden"] is True and got["again"] is True and got["stored2"] == "false"


def test_the_list_summary_and_a_confirmed_reset(run_page):
    got = settings_page(
        run_page,
        """
        await T.wait('#demo-next-go');
        await JOBWATCH_DEMO.files.ready();
        await JOBWATCH_DEMO.guideState();
        JOBWATCH_DEMO.flag('tour'); JOBWATCH_DEMO.flag('prepared');
        await JOBWATCH_DEMO.guideState();
        T.click('[data-ask=list]');
        const out = {question: T.text('.set-question'), buttons: T.$$('[data-set=next] .set-ask button').map(b => b.textContent)};
        T.click('[data-cancel=list]');
        out.afterCancel = {asks: !!T.$('[data-ask=list]'), tour: localStorage.getItem('jobwatch.demo.tour')};
        T.click('[data-ask=list]'); T.click('[data-confirm=list]');
        await T.sleep(250);
        out.after = {tour: localStorage.getItem('jobwatch.demo.tour'), state: await JOBWATCH_DEMO.guideState(), summary: T.text('#set-next-summary'), toast: T.text('#ans-toast')};
        return out;
        """,
    )
    assert got["question"] == "Forget what is done and set aside, and show the tour again?" and got["buttons"] == [
        "Yes, reset the list",
        "Cancel",
    ]
    assert got["afterCancel"] == {"asks": True, "tour": "true"}  # cancelling forgets nothing
    assert (
        got["after"]["tour"] is None
        and got["after"]["state"]["done"] == 0
        and got["after"]["toast"] == "The list is reset"
    )
    assert got["after"]["summary"] == f"{got['after']['state']['open']} to do · 0 done · 0 set aside"


def test_resetting_the_demo_clears_what_the_visitor_changed_after_asking(run_page):
    got = settings_page(
        run_page,
        """
        await JOBWATCH_DEMO.files.ready();
        JOBWATCH_DEMO.files.write('reference/answers/facts.md', 'changed');
        localStorage.setItem('jobwatch.marks', JSON.stringify({a: {mark: 'interested'}}));
        localStorage.setItem('rtk.theme', 'dark');
        T.click('[data-ask=demo]');
        const out = {question: T.text('[data-set=data] .set-question'), untouched: window.__home === undefined};
        T.click('[data-cancel=demo]');
        out.afterCancel = {marks: localStorage.getItem('jobwatch.marks') !== null, file: JOBWATCH_DEMO.files.read('reference/answers/facts.md')};
        T.click('[data-ask=demo]'); T.click('[data-confirm=demo]');
        out.after = {went: window.__home === true, keys: localStorage.length, marks: localStorage.getItem('jobwatch.marks'), file: JOBWATCH_DEMO.files.read('reference/answers/facts.md')};
        return out;
        """,
    )
    assert (
        got["question"] == "Clear every change you made in this browser, including your answers?"
        and got["untouched"] is True
    )
    assert got["afterCancel"] == {"marks": True, "file": "changed"}
    assert got["after"] == {
        "went": True,
        "keys": 0,
        "marks": None,
        "file": None,
    }  # everything gone; the visitor is sent to the start


def test_the_settings_page_has_a_short_tour(run_page):
    got = settings_page(
        run_page,
        """
        T.click('#demo-tour-go');
        const card = await T.wait('#demo-tour-card');
        const seen = [];
        for (let i = 0; i < 6; i++) {
          seen.push(card.querySelector('h2').textContent);
          const b = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (b.textContent === 'Done') break;
          b.click();
        }
        return seen;
        """,
    )
    assert got == ["Theme", "Welcome", "What's new", "What to do next", "Start over"]


def test_the_document_editor_works_on_sample_files_without_a_server(run_page):
    vfs = (
        "window.DEMO_VFS = "
        + json.dumps(build.vfs_files())
        + ";window.DEMO_RULES = "
        + json.dumps(build.demo_rules())
        + ";"
    )
    html = (
        build.inject(build.editor_page())
        .replace('<script src="data/vfs.js"></script>', "")
        .replace('<script src="data/rules.js"></script>', "")
    )
    got = run_page(
        {D: []},
        """
        await T.wait(() => T.$$('#lengths tr').length && T.$('#text').value);
        const out = {docs: T.$$('#doc option').length, axe: await T.axe(document)};
        T.$('#text').value += ' robust';
        T.$('#text').dispatchEvent(new Event('input'));
        await T.wait(() => /robust/.test(T.text('#issues')));
        T.click('#save');
        await T.wait(() => T.text('#status') === 'Saved.');
        const rules = T.$('#rules');
        out.rules = rules.options.length > 10;
        rules.value = 'default/ats-plain';
        rules.dispatchEvent(new Event('change'));
        await T.wait(() => /Default plugin/.test(T.text('#origin')));
        T.click('#t-design');
        T.click('[data-key=accent] .rk-swatch[aria-label=Rust]');
        await T.wait(() => !T.$('#changes').hidden);
        out.marked = T.$$('.field.changed').map(f => f.dataset.key);
        T.click('#rules-new');
        await T.wait('#rtk-ask-input');
        T.$('#rtk-ask-input').value = 'Mine';
        T.click('#rtk-ask-ok');
        await T.wait(() => T.$('#rules').value === 'mine/mine');
        out.from = T.text('#origin .badge-src');
        out.axe2 = await T.axe(document);
        return out;
        """,
        html=html,
        page="editor.html",
        before=BEFORE + vfs,
        files={
            **FILES,
            "demo-editor.js": (DEMO_DIR / "demo-editor.js").read_text(),
            "demo-preview.js": (DEMO_DIR / "demo-preview.js").read_text(),
            "controls.js": (build.OUTPUTS / "controls.js").read_text(),
        },
        ready="#lengths tr",
        hash=D,
        timeout=120,
        axe=True,
    )
    assert got == {
        "docs": 3,
        "axe": [],
        "rules": True,
        "from": "Yours (this browser)",
        "marked": ["accent"],
        "axe2": [],
    }
