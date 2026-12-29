"""Clicking a part of the editor's page preview opens the setting, or the line of text, behind it."""

import importlib.util
from pathlib import Path

from rtk_server.app import STATIC

_spec = importlib.util.spec_from_file_location("preview_tests", Path(__file__).with_name("test_demo_preview.py"))
_preview = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_preview)

SCRIPT = (_preview.build.EDITOR.parent / "preview-click.js").read_text()

# helpers for the page script: the parts of the preview, a choice in the chooser, the open tab
HELP = """
const doc = () => T.$('#preview').contentDocument;
await T.wait(() => doc().querySelector('[data-rk-part]') && T.$('.field[data-key=bullet]'));
const chosen = () => [...document.querySelectorAll('#rk-choose [data-go]')].map(b => b.dataset.go);
const tab = () => T.$('[role=tab][aria-selected=true]').id;
const click = sel => doc().querySelector(sel).click();
"""


def editor(run_page, script, **kw):
    return _preview.run_page_editor(run_page, HELP + script, {"preview-click.js": SCRIPT}, **kw)


def test_every_visible_part_of_a_resume_leads_somewhere(run_page):
    got = editor(
        run_page,
        """
        const parts = ['h1', '.contact', 'h2', '.summary', '.role-head', '.sec-experience .dates',
                       '.sec-experience li', '.skills li', '.edu', '.page'];
        const out = {};
        for (const sel of parts) {
          const node = doc().querySelector(sel);
          node.click();
          out[sel] = chosen().length || (T.$('.rk-found') ? 1 : 0);
        }
        out.editable = doc().getElementById('content').contentEditable;
        return out;
        """,
    )
    assert got.pop("editable") == "false"
    assert all(got.values()), got


def test_a_choice_opens_its_tab_or_selects_the_line(run_page):
    got = editor(
        run_page,
        """
        click('.sec-experience li');
        const offered = chosen();
        T.click('#rk-choose [data-go=bullet]');
        const setting = [tab(), T.$('.rk-found').dataset.key, T.$('.rk-found').contains(document.activeElement)];
        const node = doc().querySelector('.sec-experience li');
        node.focus();
        node.dispatchEvent(new (doc().defaultView.KeyboardEvent)('keydown', {key: 'Enter', bubbles: true}));
        T.click('#rk-choose [data-go=text]');
        const area = T.$('#text');
        const line = area.value.slice(area.selectionStart, area.selectionEnd);
        const text = [tab(), line.includes(node.textContent.slice(0, 30)), !!T.$('#rk-choose')];
        click('h2');
        T.$('#rk-choose button').dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
        return {offered, setting, text, closed: !T.$('#rk-choose'), stops: node.getAttribute('tabindex')};
        """,
    )
    assert got["offered"][0] == "text" and {"bullet", "bullets_per_role", "body_size"} <= set(got["offered"])
    assert got["setting"] == ["t-design", "bullet", True]
    assert got["text"] == ["t-text", True, False]
    assert got["closed"] and got["stops"] == "0"


def test_a_cover_letter_leads_to_its_settings(run_page):
    got = editor(
        run_page,
        """
        const pick = T.$('#doc');
        pick.value = 'base/CoverLetter_Base.txt';
        pick.dispatchEvent(new Event('change'));
        await T.wait(() => doc().querySelector('header .name[data-rk-part]') && T.$('.field[data-key=max_words]'));
        const out = {};
        for (const sel of ['.name', '.contact', '.date', '.to', '#content > p:not([class])', '.signoff', '.page']) {
          const node = doc().querySelector(sel);
          if (!node) { out[sel] = 'absent'; continue; }
          node.click();
          out[sel] = chosen().length || (T.$('.rk-found') ? 1 : 0);
        }
        return out;
        """,
    )
    assert all(v and v != "absent" for v in got.values()), got


def test_the_demo_site_ships_the_script():
    assert "preview-click.js" in _preview.build.REQUIRED
    assert '<script src="preview-click.js"></script>' in _preview.build.editor_page()


def test_the_server_serves_the_script():
    assert STATIC["preview-click.js"].read_text() == SCRIPT
