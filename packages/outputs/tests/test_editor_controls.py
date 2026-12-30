"""The editor keeps unsaved settings, the preview follows its frame, and every page draws the toolkit's
own dropdowns. Everything is made up."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("preview_setup", Path(__file__).with_name("test_demo_preview.py"))
assert _spec and _spec.loader
_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_setup)
editor, D = _setup.editor, _setup.D


def test_unsaved_settings_are_not_dropped_without_asking(run_page):
    got = editor(
        run_page,
        """
        const change = (id, value) => { T.$(id).value = value; T.$(id).dispatchEvent(new Event('change')); };
        const answer = async label => {
          await T.wait('dialog.rk-ask');
          T.click([...T.$('dialog.rk-ask').querySelectorAll('button')].find(b => b.textContent === label));
          await T.wait(() => !T.$('dialog.rk-ask'));
        };
        const leave = () => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; };
        await T.wait(() => T.$('#rules').options.length > 5);
        const out = {clean: leave()};
        T.click('#t-layout');
        T.click('[data-layout="default/compact"]');
        out.leave = leave();
        change('#rules', 'default/ats-plain');
        await answer('Cancel');
        out.kept = [T.$('#rules').value, T.$('#changes').hidden];
        const first = T.$('#doc').value;
        change('#doc', 'base/CoverLetter_Base.txt');
        await answer('Cancel');
        out.same = T.$('#doc').value === first;
        change('#rules', 'default/ats-plain');
        await answer('Discard');
        await T.wait(() => T.$('#changes').hidden);
        out.after = T.$('#rules').value;
        return out;
        """,
    )
    assert got == {"clean": False, "leave": True, "kept": ["", False], "same": True, "after": "default/ats-plain"}


def test_the_preview_rescales_with_its_frame(run_page):
    got = editor(
        run_page,
        """
        // headless Chrome may never draw the frame a real resize is reported on: stand in for the observer
        let resized;
        window.ResizeObserver = class { constructor(f) { resized = f; } observe() {} };
        const frame = document.createElement('iframe');
        frame.sandbox = 'allow-same-origin';
        frame.style.width = '400px';
        document.body.append(frame);
        await new Promise(done => window.RTKUI.pagePreview(frame, '<html><head></head><body><div class="page"><div id="content"></div></div></body></html>', done));
        const zoom = () => Number(frame.contentDocument.documentElement.style.zoom || getComputedStyle(frame.contentDocument.documentElement).zoom);
        const narrow = zoom();
        frame.style.width = '900px';
        resized();
        return [narrow < 0.5, zoom()];
        """,
    )
    assert got == [True, 1]


def test_the_results_and_profiles_pages_draw_their_own_dropdowns(run_page, job):
    for page, ready in (("index.html", "#main .card.job"), ("preferences.html", "#profile")):
        got = run_page(
            {D: [job(id="a")]},
            """
            await T.wait(() => T.$$('.rk-sel').length);
            const plain = T.$$('select').filter(s => !s.classList.contains('sr-only') && getComputedStyle(s).display !== 'none').length;
            const unnamed = T.$$('.rk-btn').filter(b => !(b.getAttribute('aria-label') || b.getAttribute('aria-labelledby')) || b.getAttribute('aria-label') === 'Choose').map(b => b.parentElement.querySelector('select').outerHTML.slice(0, 200));
            return [plain, unnamed];
            """,
            page=page,
            ready=ready,
            hash=D,
        )
        assert got == [0, []], (page, got)


def test_a_dropdown_near_the_bottom_opens_over_the_page_not_inside_its_list(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        """
        await T.wait(() => window.RTKUI);
        const box = document.createElement('div');
        box.style.cssText = 'position:fixed;left:20px;bottom:10px;height:40px;width:300px;overflow:auto';
        box.innerHTML = '<select aria-label="Status"><option>Pending</option><option>Offer</option><option>Rejected</option><option>Ghosted</option></select>';
        document.body.append(box);
        await T.wait(() => box.querySelector('.rk-btn'));
        box.querySelector('.rk-btn').click();
        const list = box.querySelector('.rk-pop'), r = list.getBoundingClientRect();
        const seen = [...list.children].every(o => { const q = o.getBoundingClientRect(); return o.contains(document.elementFromPoint(q.left + 5, q.top + q.height / 2)); });
        const open = [seen, r.bottom <= box.getBoundingClientRect().top + 1, box.scrollHeight <= box.clientHeight];
        window.dispatchEvent(new Event('resize'));
        return [...open, list.hidden];
        """,
        hash=D,
    )
    assert got == [True, True, True, True]


def test_the_run_banner_counts_matches_apart_from_rejected_jobs(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        """
        await T.wait(() => typeof arrivedCounts === 'function' && DATA);
        const count = statuses => {
          DATA = {...DATA, jobs: statuses.map((status, i) => ({id: 'n' + i, status}))};
          ARRIVED = new Set(DATA.jobs.map(j => j.id));
          return arrivedCounts();
        };
        return [count(['rejected', 'rejected']), count(['match', 'rejected']), count(['match', 'less']), count([])];
        """,
        hash=D,
    )
    assert got == ["no new matches (2 new rejected)", "1 new match (1 new rejected)", "2 new matches", ""]


def test_a_preview_is_given_no_scripts_to_block(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        """
        await T.wait(() => window.RTKUI);
        const frame = document.createElement('iframe');
        frame.sandbox = 'allow-same-origin';
        document.body.append(frame);
        window.RTKUI.pagePreview(frame, '<html><head></head><body><script>var x = 1;</script><p>text</p></body></html>');
        return [frame.srcdoc.includes('<script'), frame.srcdoc.includes('<p>text</p>')];
        """,
        hash=D,
    )
    assert got == [False, True]
