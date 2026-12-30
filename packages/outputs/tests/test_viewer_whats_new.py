"""What's new" (#166): shown once, to a browser that has used the pages, and listed on releases.html."""

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"
ALLOW = "window.RTK_NO_WHATSNEW = false;\n"


def test_someone_who_used_the_pages_sees_it_once(run_page, job):
    got = run_page(
        {DAY: [job()]},
        """
        const dlg = await T.wait('#whatsnew[open]');
        await T.wait(() => dlg.querySelector('.wn-shot')?.src.startsWith('data:image/'));
        const out = {head: dlg.querySelector('h2').textContent, items: dlg.querySelectorAll('.wn-dot').length,
                     axe: await T.axe(dlg), seen: localStorage.getItem('rtk.whatsnew.seen'), titles: []};
        for (let i = 0; i < out.items; i++) { out.titles.push(dlg.querySelector('.wn-slide h3').textContent); T.click('#whatsnew-next'); }
        out.closed = !T.$('#whatsnew[open]');
        T.click('#whatsnew-open');
        out.again = !!T.$('#whatsnew[open]');
        return out;
        """,
        before=ALLOW + "localStorage.setItem('jobwatch.marks', '{}');",
        axe=True,
    )
    assert got["head"].startswith("What's new in ") and got["items"] >= 3 and got["axe"] == [], got["axe"]
    assert got["seen"] and got["closed"] and got["again"]
    assert len(set(got["titles"])) == got["items"]  # Next walked them all, and "Got it" closed it


# this browser has already seen these very highlights
SEEN = """const get = Storage.prototype.getItem;
Storage.prototype.getItem = function (k) {
  return k === 'rtk.whatsnew.seen' && window.RTKWhatsNew ? window.RTKWhatsNew.stamp : get.call(this, k);
};"""


@pytest.mark.parametrize("before", ["", SEEN])
def test_a_first_visit_or_a_seen_version_is_left_alone(run_page, job, before):
    got = run_page(
        {DAY: [job()]},
        "await T.sleep(900); return {open: !!T.$('#whatsnew[open]'), link: !!T.$('#whatsnew-open')};",
        before=ALLOW + before,
    )
    assert got == {"open": False, "link": True}


def test_it_comes_back_when_the_highlights_change(run_page, job):
    got = run_page(
        {DAY: [job()]},
        "await T.wait('#whatsnew[open]'); return localStorage.getItem('rtk.whatsnew.seen');",
        before=ALLOW + "localStorage.setItem('rtk.whatsnew.seen', '0.0.3.older');",
    )
    assert got.startswith("0.0.3.") and got != "0.0.3.older"


def test_releases_page_lists_every_version(run_page):
    got = run_page({}, "return T.texts('#releases h2');", page="releases.html", ready="#releases h2")
    assert got[:2] == ["Version 0.0.3", "Version 0.0.2"]
