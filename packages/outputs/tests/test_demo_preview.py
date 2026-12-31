"""The demo's live page preview (demo-preview.js): the classic format's stylesheet, the design settings and
the content rules, in the document editor and in Prepare. Everything is made up."""

import importlib.util
import json
from pathlib import Path

from rtk_documents import rules
from rtk_format_classic import build as build_resume
from rtk_format_classic import build_letter

_spec = importlib.util.spec_from_file_location("demo_answers_setup", Path(__file__).with_name("test_demo_answers.py"))
_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_setup)
BEFORE, D, SITE, build = _setup.BEFORE, _setup.D, _setup.SITE, _setup.build

DEMO_DIR = Path(__file__).resolve().parents[3] / "demo"
RESUME = (Path(__file__).resolve().parents[3] / "examples/user/base/Resume_Base.txt").read_text()
BOOK = build.demo_rules()
SCRIPTS = {
    "demo-preview.js": (DEMO_DIR / "demo-preview.js").read_text(),
    "demo-editor.js": (DEMO_DIR / "demo-editor.js").read_text(),
    "controls.js": (build.OUTPUTS / "controls.js").read_text(),
}
DATA = "window.DEMO_VFS = " + json.dumps(build.vfs_files()) + ";window.DEMO_RULES = " + json.dumps(BOOK) + ";"
EDITOR_HTML = (
    build.inject(build.editor_page())
    .replace('<script src="data/vfs.js"></script>', "")
    .replace('<script src="data/rules.js"></script>', "")
)
DESIGN = {
    "accent": "#c2410c",
    "font": "Georgia",
    "body_size": 11,
    "line_height": 1.5,
    "name_size": 24,
    "margin_side": 0.5,
    "margin_top": 0.4,
    "bullet": "•",
    "heading_style": "uppercase",
    "top_rule": False,
    "paper": "a4",
    "columns": "skills-right",
    "order": "skills-first",
    "header": "band",
    "heading_mark": "bar",
    "section_space": 7,
    "dates_side": "right",
    "role_line": "line",
    "section_shade": True,
}


def run_page_editor(run_page, script, extra, **kw):
    return run_page(
        {D: []},
        "await T.wait(() => T.$('#preview').contentDocument.querySelector('.page'));" + script,
        html=EDITOR_HTML,
        page="editor.html",
        before=BEFORE + DATA,
        files={**SITE, **SCRIPTS, **extra},
        ready="#lengths tr",
        hash=D,
        timeout=120,
        **kw,
    )


def editor(run_page, script, **kw):
    return run_page_editor(run_page, script, {}, **kw)


def test_the_demo_styles_a_page_the_way_the_toolkit_does(run_page):
    got = editor(
        run_page,
        f"""
        const d = {json.dumps(DESIGN)};
        return [DEMO_PREVIEW.designCss(d, 'resume'), DEMO_PREVIEW.designCss(Object.assign({{}}, d, {{header: 'side'}}), 'letter')];
        """,
    )
    assert got == [rules.design_css(DESIGN, "resume"), rules.design_css({**DESIGN, "header": "side"}, "letter")]


def test_the_content_rules_change_the_page(run_page):
    text = RESUME.replace("➢ Mentored three", "➢ Led my team of three")
    got = editor(
        run_page,
        f"""
        const text = {json.dumps(text)};
        const page = R => {{
          const made = DEMO_PREVIEW.render('base/Resume_Base.txt', text, R, {{}});
          const doc = new DOMParser().parseFromString(made.html, 'text/html');
          return {{heads: [...doc.querySelectorAll('h2')].map(h => h.textContent), dates: doc.querySelector('.dates').textContent,
            verbs: [...doc.querySelector('ul').children].map(li => li.textContent.split(' ')[0]),
            body: doc.getElementById('content').textContent, effects: made.effects.join(' / ')}};
        }};
        return {{fewer: page({{sections: ['EXPERIENCE', 'EDUCATION'], require_dates_caps: false}}),
          caps: page({{require_dates_caps: true, vary_opening_verbs: true, no_first_person: true}}),
          short: page({{bullets_per_role: [2], exact_bullets: true, positions_max: 1}})}};
        """,
    )
    assert got["fewer"]["heads"] == ["Experience", "Education"] and got["fewer"]["dates"] == "March 2022 - Current"
    assert "left out Summary, Skills" in got["fewer"]["effects"]
    assert got["caps"]["dates"] == "MARCH 2022 - CURRENT"
    assert len(set(got["caps"]["verbs"])) == len(got["caps"]["verbs"])  # the repeated "Led" was changed
    assert " my " not in got["caps"]["body"] and "reworded" in got["caps"]["effects"]
    assert len(got["short"]["verbs"]) == 2 and "Globex" not in got["short"]["body"]


def test_the_editor_redraws_the_page_as_settings_change(run_page):
    got = editor(
        run_page,
        """
        const frame = () => T.$('#preview').contentDocument;
        const style = (sel, prop) => T.$('#preview').contentWindow.getComputedStyle(frame().querySelector(sel))[prop];
        await T.wait(() => /Fits on one page/.test(T.text('#fit')));
        const before = {line: style('li', 'lineHeight'), name: style('h1', 'fontSize'), heads: frame().querySelectorAll('h2').length};
        T.click('#t-design');
        for (const [key, value] of [['line_height', 1.8], ['name_size', 20]]) {
          const input = T.$('[data-key=' + key + '] input[type=range]');
          input.value = value;
          input.dispatchEvent(new Event('input'));
        }
        T.click('#t-rules');
        const rules = T.$('#rules');
        rules.value = 'default/early-career';
        rules.dispatchEvent(new Event('change'));
        await T.wait('#rtk-ask-ok');  // the slider changes above are not saved
        T.click('#rtk-ask-ok');
        await T.wait(() => frame().querySelectorAll('h2').length === 3);
        const skills = [...T.$$('[data-key=sections] .rk-seg button')].find(b => b.textContent === 'Skills');
        T.click(skills);
        await T.wait(() => frame().querySelectorAll('h2').length === 2);
        return {before, effects: T.text('#effects'), changed: T.$$('.field.changed').map(f => f.dataset.key)};
        """,
    )
    assert got["before"]["heads"] == 4
    assert "left out Experience" in got["effects"] and got["changed"] == ["sections"]


def test_prepare_shows_the_page_and_follows_the_rules_picked(run_page, job):
    persona = f"window.DEMO_PERSONA = {json.dumps(build.persona())};"
    got = run_page(
        {D: [job(id="a", title="Staff Engineer", company="Acme Corp", skills=["React"], my_skills=["React"])]},
        "window.JOBWATCH_DEMO = {tickMs: 120, stepMs: 20};"
        + f"(0, eval)({json.dumps((DEMO_DIR / 'demo.js').read_text())});"
        + f"(0, eval)({json.dumps((DEMO_DIR / 'demo-prepare.js').read_text())});"
        + """
        T.click(T.$('#main .card.job .prepbtn'));
        const dlg = T.$('#demo-prep');
        await T.wait(() => dlg.querySelector('[role=tablist]'), 8000);
        T.click([...dlg.querySelectorAll('[role=tab]')].find(t => t.textContent === 'Resume'));
        await T.wait(() => dlg.querySelector('.dp-frame') && dlg.querySelector('.dp-frame').contentDocument && dlg.querySelector('.dp-frame').contentDocument.querySelector('h2'), 8000);
        const frame = () => dlg.querySelector('.dp-frame').contentDocument;
        const before = frame().querySelectorAll('h2').length;
        const pick = dlg.querySelector('.dp-rules select');
        pick.value = 'default/early-career';
        pick.dispatchEvent(new Event('change'));
        await T.wait(() => frame().querySelectorAll('h2').length === 3);
        const edit = dlg.querySelector('.dp-rules a');
        edit.addEventListener('click', e => e.preventDefault());
        T.click(edit);
        return {before, hidden: dlg.querySelector('.dp-paper').hidden, fit: dlg.querySelector('.dp-fitline').textContent,
          link: edit.getAttribute('href'), use: DEMO_PREVIEW.store().use};
        """,
        files={
            **SITE,
            **SCRIPTS,
            "data/persona.js": persona,
            "data/rules.js": "window.DEMO_RULES = " + json.dumps(BOOK) + ";",
        },
        ready="#main .card.job",
        hash=D,
        timeout=120,
    )
    path = "tailored/Acme-Corp/Resume_Acme-Corp.txt"
    assert got["before"] == 4 and got["hidden"] is True and "page" in got["fit"]
    assert got["link"] == "editor.html?path=tailored%2FAcme-Corp%2FResume_Acme-Corp.txt"
    assert got["use"] == {path: "default/early-career"}


def test_the_servers_prepare_dialog_previews_a_document_with_any_rules(run_page):
    server_js = build.EDITOR.with_name("server.js").read_text()
    stub = """
      window.RTK_SERVER = {};
      window.__asked = [];
      window.fetch = (url, opts) => {
        const reply = v => Promise.resolve(new Response(JSON.stringify(v), {status: 200}));
        if (url === '/api/documents') return reply([{path: 'base/Resume_Base.txt', company: 'Base documents', type: 'Resume', key: ''}]);
        if (url.startsWith('/api/document?')) return reply({path: 'base/Resume_Base.txt', text: 'Jane Doe'});
        if (url.startsWith('/api/rules?')) return reply({assigned: '', profiles: [{id: 'default/ats-plain', name: 'ATS plain'}]});
        if (url === '/api/preview') {
          const sent = JSON.parse(opts.body);
          window.__asked.push(sent.rules);
          return reply({html: '<html lang="en"><head></head><body><h2>' + (sent.rules || 'none') + '</h2></body></html>'});
        }
        return Promise.resolve(new Response('{}', {status: 404}));
      };
    """
    got = run_page(
        {D: []},
        stub
        + f"(0, eval)({json.dumps(SCRIPTS['controls.js'])});(0, eval)({json.dumps(server_js)});"
        + """
        window.RTK_SERVER.prepare({title: 'Staff Engineer', company: 'Acme', url: '', posting: '', request: 'x'});
        T.click('#rtk-prepare-documents');
        const frame = () => T.$('#rtk-prepare iframe') && T.$('#rtk-prepare iframe').contentDocument;
        const head = () => frame() && frame().querySelector('h2') && frame().querySelector('h2').textContent;
        await T.wait(() => head() === 'none');
        const pick = T.$('#rtk-prepare select[aria-label="Rules to preview with"]');
        pick.value = 'default/ats-plain';
        pick.dispatchEvent(new Event('change'));
        await T.wait(() => head() === 'default/ats-plain');
        return window.__asked;
        """,
        ready="#main",
        hash=D,
        timeout=60,
    )
    assert got == ["", "default/ats-plain"]


def test_a_cover_letter_previews_on_the_letter_page(run_page):
    got = editor(
        run_page,
        """
        const text = window.DEMO_VFS['base/CoverLetter_Base.txt'];
        const made = DEMO_PREVIEW.render('base/CoverLetter_Base.txt', text, {bullets_max: 1, no_first_person: true}, {bullet: '•'});
        const doc = new DOMParser().parseFromString(made.html, 'text/html');
        return {kind: made.kind, bullets: doc.querySelectorAll('li').length, flagged: !!doc.querySelector('mark.flag'),
          name: !!doc.querySelector('.name'), marker: made.html.includes('li::marker{content:"•  "}'), effects: made.effects.join(' ')};
        """,
    )
    assert got["kind"] == "letter" and got["name"] and got["marker"] and got["flagged"]
    assert got["bullets"] == 1 and "Bullets, at most" in got["effects"]


def test_the_layout_tab_offers_layouts_that_really_move_the_page(run_page):
    got = editor(
        run_page,
        """
        T.click('#t-layout');
        const frame = () => T.$('#preview').contentDocument;
        const box = sel => frame().querySelector(sel).getBoundingClientRect();
        const cards = T.$$('.layout');
        const out = {count: cards.length, first: T.$('.layout[aria-pressed=true]').textContent, start: box('.sec-skills').top > box('.sec-experience').top};
        T.click('[data-layout="default/skills-right"]');
        await T.wait(() => T.$('#preview').contentWindow.getComputedStyle(frame().querySelector('#content')).display === 'grid');
        out.beside = box('.sec-skills').left > box('.sec-experience').right - 1 && box('.sec-skills').top < box('.sec-experience').bottom;
        out.under = box('.sec-education').top - box('.sec-skills').bottom < 40;
        out.pressed = T.$$('.layout[aria-pressed=true]').map(b => b.textContent);
        T.click('[data-layout="default/shaded-sidebar"]');
        await T.wait(() => T.$('#preview').contentWindow.getComputedStyle(frame().querySelector('.page')).backgroundImage !== 'none');
        out.fromTop = box('.sec-skills').top < box('.sec-summary').top && box('.sec-summary').right <= box('.sec-skills').left;
        out.unsaved = !T.$('#changes').hidden;
        T.click('[data-layout="default/classic"]');
        await T.wait(() => T.$('#changes').hidden);
        out.axe = await T.axe(document);
        return out;
        """,
        axe=True,
    )
    assert got["count"] >= 12 and got["first"] == "Classic" and got["start"]
    assert (
        got["fromTop"]
        and got["beside"]
        and got["under"]
        and got["pressed"] == ["Skills on the right"]
        and got["unsaved"]
    )
    assert got["axe"] == []


def test_cover_letter_layouts_move_the_header(run_page):
    got = editor(
        run_page,
        """
        const doc = T.$('#doc');
        doc.value = 'base/CoverLetter_Base.txt';
        doc.dispatchEvent(new Event('change'));
        const frame = () => T.$('#preview').contentDocument;
        await T.wait(() => frame() && frame().querySelector('.name') && T.$$('.layout').length);
        T.click('#t-layout');
        const count = T.$$('.layout').length;
        T.click('[data-layout="default/letter-side-header"]');
        await T.wait(() => frame().querySelector('header') && T.$('#preview').contentWindow.getComputedStyle(frame().querySelector('#content')).display === 'grid');
        const box = sel => frame().querySelector(sel).getBoundingClientRect();
        const out = {count, beside: box('header').right <= box('.date').left, unsaved: !T.$('#changes').hidden};
        out.axe = await T.axe(document);
        return out;
        """,
        axe=True,
    )
    assert got == {"count": 12, "beside": True, "unsaved": True, "axe": []}


def test_the_demo_builds_the_same_page_as_the_classic_format(run_page):
    letter = (Path(__file__).resolve().parents[3] / "examples/user/base/CoverLetter_Base.txt").read_text()
    lines = [x.strip() for x in RESUME.splitlines() if x.strip()]
    name, role = [x.strip() for x in lines[0].split("|", 1)]
    sections, now = {}, ""
    for x in lines[2:]:
        if x in ("SUMMARY", "EXPERIENCE", "SKILLS", "EDUCATION"):
            now, sections[x] = x, []
        else:
            sections[now].append(x)
    blocks = [[x.strip() for x in b.splitlines()] for b in letter.strip().split("\n\n")]
    real = {"resume": build_resume(name, role, lines[1], sections), "letter": build_letter(blocks)[1]}
    got = editor(
        run_page,
        f"""
        const real = {json.dumps(real)};
        const tree = node => [...node.children].map(x => [x.tagName, x.getAttribute('class') || '',
          x.children.length ? '' : x.textContent.trim().replace(/\\s+/g, ' '), tree(x)]);
        const parse = html => new DOMParser().parseFromString(html, 'text/html');
        const out = {{}};
        for (const [kind, path] of [['resume', 'base/Resume_Base.txt'], ['letter', 'base/CoverLetter_Base.txt']]) {{
          const made = parse(DEMO_PREVIEW.render(path, window.DEMO_VFS[path], {{}}, {{}}).html).getElementById('content');
          out[kind] = [tree(made), tree(parse(real[kind]).body)];
        }}
        return out;
        """,
    )
    for kind, (demo_tree, real_tree) in got.items():
        assert demo_tree == real_tree, kind


def test_the_demo_editor_compares_reports_coverage_and_marks(run_page):
    got = editor(
        run_page,
        """
        localStorage.removeItem('jobwatch.demo.sent');
        T.$('#doc').value = 'tailored/Initech/Resume_Initech.txt';
        T.$('#doc').dispatchEvent(new Event('change'));
        await T.wait(() => !T.$('#mark').disabled);
        const out = {word: T.$('#docx').hidden};
        const before = T.$('#text').value;
        T.$('#text').value = before + '\\n➢ A line that is new.';
        T.$('#text').dispatchEvent(new Event('input'));
        T.click('#t-compare');
        await T.wait(() => T.$$('#diff li.add').length);
        T.click('#t-posting');
        await T.wait(() => !T.$('#cover').hidden);
        out.lists = T.texts('#named li').length + T.texts('#unnamed li').length;
        T.$('#text').value = before;
        T.$('#text').dispatchEvent(new Event('input'));
        T.click('#mark');
        await T.wait(() => !T.$('#locked').hidden);
        out.locked = T.$('#text').readOnly && T.$('#render').disabled;
        localStorage.removeItem('jobwatch.demo.sent');
        return out;
        """,
    )
    assert got["word"] and got["locked"] and got["lists"] >= 2


def test_the_posting_tab_compares_a_base_document_with_a_listed_job(run_page):
    listed = [
        {"id": "j1", "title": "Engineer", "company": "Acme", "skills": [["React", ["React"]], ["Cobol", ["Cobol"]]]}
    ]
    got = run_page(
        {D: []},
        """
        await T.wait(() => T.$('#lengths tr'));
        T.click('#t-posting');
        await T.wait(() => !T.$('#cover-empty').hidden);
        const note = T.text('#cover-note');
        T.$('#posting').value = 'j1';
        T.$('#posting').dispatchEvent(new Event('change'));
        await T.wait(() => !T.$('#cover').hidden);
        return {note, named: T.texts('#named li'), unnamed: T.texts('#unnamed li'), sum: T.text('#cover-sum')};
        """,
        html=EDITOR_HTML,
        page="editor.html",
        before=BEFORE + DATA + "window.DEMO_POSTINGS = " + json.dumps(listed) + ";",
        files={**SITE, **SCRIPTS},
        ready="#lengths tr",
        hash=D,
        timeout=120,
    )
    assert "Choose one of the demo's jobs" in got["note"]
    assert got["named"] == ["React"] and got["unnamed"] == ["Cobol"] and got["sum"].startswith("1 of 2 ")


def test_the_documents_page_has_its_own_tour_that_points_at_what_is_seen(run_page):
    got = run_page_editor(
        run_page,
        f"""
        (0, eval)({json.dumps((DEMO_DIR / "demo.js").read_text())});
        T.click('#demo-tour-go');
        const card = await T.wait('#demo-tour-card'), seen = [], small = [];
        for (let i = 0; i < 15; i++) {{
          await T.sleep(50);
          const title = card.querySelector('h2').textContent, r = T.$('#demo-tour-spot').getBoundingClientRect();
          seen.push(title);
          if (r.width < 20 || r.height < 20) small.push(title);
          const next = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (next.textContent === 'Done') break;
          next.click();
        }}
        return {{seen, small}};
        """,
        {},
    )
    assert got["seen"][:2] == ["Documents", "Pick a document"] and got["seen"][-1] == "The printed page"
    assert {"Checks", "Compare", "Posting"} <= set(got["seen"]) and got["small"] == []
