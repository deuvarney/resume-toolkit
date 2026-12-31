"""Results-page test harness: run the real viewer.html in headless Chrome.

`run_page(days, script, before="", hash="")` writes a sandbox jobs folder (index.html
plus data/index.js and one data/<day>.js per day, the layout the viewer output
writes), opens it in headless Chrome with a fresh profile, waits for the first
render, runs `script` (the body of an async JS function; `T` holds helpers) and
returns what it returns (JSON). `before` runs before the page's own script, e.g. to
seed localStorage. The clipboard is stubbed: copied text lands in `T.clipboard`.

    def test_x(run_page, job):
        got = run_page({"2026-01-02": [job(title="Staff Engineer")]},
                       "return T.texts('#main .card.job h3');")

Every job is made up (Acme etc.); never use real postings or the user's data here.
Tests that use it are marked slow and skip when Chrome isn't installed (CI sets
REQUIRE_CHROME=1 so they fail there instead).
"""

import html
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "rtk_outputs"
TEMPLATE = SRC / "viewer.html"
PAGE_FILES = (
    "shared.js",
    "shared.css",
    "preferences.html",
    "terms.js",
    "controls.js",
    "toml.js",
    "profile-edit.js",
    "whats-new.js",
    "whats-new-shots.js",
    "releases.html",
)
# axe-core, for the accessibility tests only (never copied into the pages a user gets)
AXE = Path(__file__).resolve().parent / "vendor" / "axe.min.js"
CHROME_PATHS = [
    os.environ.get("CHROME", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
]
CHROME = next((p for p in CHROME_PATHS if p and Path(p).exists()), None)

HARNESS = r"""
window.RTK_NO_WHATSNEW = true;
// Browser storage kept in memory. The test clock runs ahead of real time, so the real IndexedDB can lose to the
// page's own 1.5 s "storage timed out" and a test then fails on a busy machine (#99). This answers at once, and
// refuses what the real one refuses (a handle with functions).
(() => {
  const stores = new Map();
  const store = name => {
    const m = stores.get(name) || stores.set(name, new Map()).get(name);
    const keys = () => [...m.keys()].sort();
    return {put: (v, k) => (m.set(k, structuredClone(v)), {result: k}), delete: k => (m.delete(k), {}),
      get: k => ({result: m.get(k)}), getAllKeys: () => ({result: keys()}),
      getAll: () => ({result: keys().map(k => structuredClone(m.get(k)))})};
  };
  const db = {createObjectStore: store, close() {}, transaction: () => {
    const tx = {objectStore: store};
    setTimeout(() => tx.oncomplete && tx.oncomplete());  // after the caller has made its request and set handlers
    return tx;
  }};
  Object.defineProperty(window, "indexedDB", {configurable: true, value: {
    open: () => { const r = {result: db}; queueMicrotask(() => r.onsuccess && r.onsuccess()); return r; },
    deleteDatabase: () => (stores.clear(), {})}});
})();
window.T = {
  clipboard: [],
  sleep: ms => new Promise(r => setTimeout(r, ms)),
  async wait(sel, ms = 4000) {
    const end = Date.now() + ms;
    // left on the page, so a run that never finishes can say what it was waiting for
    document.documentElement.setAttribute("data-waiting", String(sel).slice(0, 200));
    for (;;) {
      const el = typeof sel === "function" ? sel() : document.querySelector(sel);
      if (el) return el;
      if (Date.now() > end) throw new Error("timed out waiting for " + sel);
      await T.sleep(25);
    }
  },
  $: sel => document.querySelector(sel),
  $$: sel => [...document.querySelectorAll(sel)],
  text: sel => { const el = document.querySelector(sel); return el ? el.textContent.trim() : null; },
  texts: sel => [...document.querySelectorAll(sel)].map(el => el.textContent.trim()),
  click(sel) { const el = typeof sel === "string" ? document.querySelector(sel) : sel;
    if (!el) throw new Error("nothing to click: " + sel); el.click(); },
  // keydown from the page body (the page listens on document)
  key(k, opts = {}) { (document.activeElement || document.body).dispatchEvent(
    new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true, ...opts})); },
  type(sel, value) { const el = document.querySelector(sel); el.value = value;
    el.dispatchEvent(new Event("input", {bubbles: true})); el.dispatchEvent(new Event("change", {bubbles: true})); },
  cards: () => [...document.querySelectorAll("#main .card.job")].filter(el => el.offsetParent !== null),
  ids: () => T.cards().map(el => el.dataset.id),
  ls: key => { try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; } },
  // axe-core (only when the test asked for it with axe=True): serious and critical
  // WCAG 2.x A/AA violations in `context` (default: the whole page), as short records.
  async axe(context, {impacts = ["serious", "critical"], rules = {}} = {}) {
    if (!window.axe) throw new Error("run_page(..., axe=True) to load axe-core");
    const pre = document.getElementById("__result"); if (pre) pre.remove();
    const r = await window.axe.run(context || document, {
      runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]},
      rules, resultTypes: ["violations"]});
    return r.violations.filter(v => impacts.includes(v.impact)).map(v => ({id: v.id, impact: v.impact,
      help: v.help, nodes: v.nodes.slice(0, 6).map(n => ({target: n.target.join(" "), summary: (n.failureSummary || "").slice(0, 300)})),
      count: v.nodes.length}));
  },
};
try {
  Object.defineProperty(navigator, "clipboard", {configurable: true,
    value: {writeText: async t => { T.clipboard.push(t); }, readText: async () => T.clipboard.at(-1) || ""}});
} catch (e) { /* keep the page's fallback */ }
"""


def job(**over):
    """A made-up job card, as the viewer receives it (one entry of a day's `jobs`)."""
    jid = over.get("id", "acme-1")
    base = {
        "id": jid,
        "title": "Senior Software Engineer",
        "company": "Acme Corp",
        "url": f"https://example.com/jobs/{jid}",
        "location": "United States",
        "workplace": "Remote",
        "level": "Senior",
        "salary": "",
        "posted": "1 Hours Ago",  # posted the day it was found: grouping by posting date keeps it there
        "source": "boards",
        "industries": [],
        "hq": "",
        "employees": None,
        "status": "match",
        "is_new": False,
        "salary_low": 0,
        "salary_high": 0,
        "age_minutes": 60,
        "skills": ["React", "TypeScript"],
        "lacking_skills": [],
        "my_skills": ["React", "TypeScript"],
        "flags": [],
        "has_required_section": True,
        "warnings": [],
        "less_preferred": [],
        "posting": f"postings/{jid}.md",
        "applied": None,
        "repost_of": None,
        "lacking_stacks": [],
        "labor_cert": None,
        "skills_from": "description",
        "signals": {"ratings": [], "layoffs": None},
        "research": [],
        "score": 60,
        "score_why": ["+12 salary not listed (neutral)", "+12 your stack in the posting: React, TypeScript"],
    }
    base.update(over)
    return base


def day_data(day, jobs, runs=None, live=None):
    return {
        "day": day,
        "jobs": jobs,
        "runs": runs
        if runs is not None
        else [
            {
                "at": "09:00",
                "days": 1,
                "pages": 1,
                "listed": len(jobs),
                "seconds": 5,
                "new": len(jobs),
                "seen_before": 0,
                "status": "done",
            }
        ],
        "errors": [],
        "live": live,
    }


def write_site(
    root,
    days,
    before="",
    script="return null;",
    hash_="",
    page="index.html",
    files=None,
    ready=None,
    axe=False,
    html=None,
):
    """The jobs folder layout the viewer output writes, plus the test script. `page` is
    the page opened (index.html or preferences.html); `files` adds {relative path: text}
    (e.g. data/settings.js); `ready` is what to wait for before the script runs; `html` is the page's own
    text, for a page that isn't one of the toolkit's templates (the demo's)."""
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)
    for day, value in days.items():
        d = value if isinstance(value, dict) else day_data(day, value)
        (data / f"{day}.js").write_text(
            f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH[{json.dumps(day)}] = {json.dumps(d)};\n"
        )
    (data / "index.js").write_text(
        f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.days = {json.dumps(sorted(days))};\n"
    )
    (root / "postings").mkdir(exist_ok=True)
    test_js = (
        HARNESS
        + "\n"
        + before
        + "\naddEventListener('load', async () => {\n  let out;\n  try {\n"
        + f"    await T.wait({json.dumps(ready or '#main .card, #main .empty, #main p')});\n"
        + "    out = {ok: true, value: await (async () => {\n"
        + script
        + "\n    })()};\n  } catch (e) { out = {ok: false, error: String(e && e.stack || e)}; }\n"
        + "  const pre = document.createElement('pre'); pre.id = '__result';\n"
        + "  pre.textContent = JSON.stringify(out === undefined ? null : out); document.body.append(pre);\n});\n"
    )
    (root / "test.js").write_text(test_js)
    for name in PAGE_FILES:  # written next to index.html by the viewer output
        (root / name).write_text((SRC / name).read_text())
    for rel, text in (files or {}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    src = TEMPLATE if page == "index.html" else SRC / page
    tags = '<script src="test.js"></script>'
    if axe:
        (root / "axe.min.js").write_text(AXE.read_text())
        tags += '<script src="axe.min.js"></script>'
    html_ = (src.read_text() if html is None else html).replace("<head>", "<head>\n" + tags, 1)
    (root / page).write_text(html_)
    return (root / page).as_uri() + (f"#{hash_}" if hash_ else "")


def chrome_dom(url, profile, timeout=120, window=None, scheme=None, tries=2):
    """The page's DOM after the test script ran. Headless Chrome can linger after
    dumping it, so watch the output file and stop Chrome once the result is there.
    A launch that produced no page at all is tried once more (never a failed test)."""
    out = Path(str(profile) + ".html")
    cmd = [
        CHROME,
        "--headless=new",
        # a machine set to reduce motion (GitHub's Mac runners are) changes what the pages do; a test that wants
        # reduced motion stubs matchMedia
        "--force-prefers-no-reduced-motion",
        "--disable-gpu",
        "--no-sandbox" if os.environ.get("CI") else "--no-first-run",
        "--no-first-run",
        "--no-default-browser-check",
        "--allow-file-access-from-files",
        f"--user-data-dir={profile}",
        "--virtual-time-budget=15000",
        *([f"--window-size={window[0]},{window[1]}"] if window else []),
        # prefers-color-scheme for the page: "dark" or "light" (Blink: 0 = dark, 1 = light)
        *([f"--blink-settings=preferredColorScheme={0 if scheme == 'dark' else 1}"] if scheme else []),
        "--dump-dom",
        url,
    ]
    with out.open("w") as fh:
        p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.DEVNULL)
        start = time.time()
        try:
            while time.time() - start < timeout:
                text = out.read_text(errors="replace")
                if '<pre id="__result">' in text and "</html>" in text:
                    break
                if p.poll() is not None:
                    break
                time.sleep(0.2)
        finally:
            p.kill()
            p.wait()
    text = out.read_text(errors="replace")
    if "<html" not in text and tries > 1:
        return chrome_dom(url, Path(str(profile) + "-again"), timeout, window, scheme, tries - 1)
    return text


def result_of(dom):
    start = dom.find('<pre id="__result">')
    if start < 0:
        waiting = re.search(r'<html[^>]*\sdata-waiting="([^"]*)"', dom)
        step = f" It was waiting for: {html.unescape(waiting.group(1))}" if waiting else ""
        raise AssertionError(f"the page never finished the test script.{step}\n" + dom[-2000:])
    raw = dom[start + len('<pre id="__result">') : dom.index("</pre>", start)]
    out = json.loads(html.unescape(raw))
    if not out or not out.get("ok"):
        raise AssertionError("test script failed in the page: " + (out or {}).get("error", "no result"))
    return out["value"]


@pytest.fixture
def chrome_binary():
    if not CHROME:
        pytest.skip("Chrome not installed")
    return CHROME


@pytest.fixture
def run_page(tmp_path):
    if not CHROME:
        if os.environ.get("REQUIRE_CHROME"):
            pytest.fail("REQUIRE_CHROME is set but Chrome wasn't found (set CHROME to its path)")
        pytest.skip("Chrome not installed")
    n = 0

    def run(
        days,
        script,
        before="",
        hash="",
        page="index.html",
        files=None,
        ready=None,
        window=None,
        scheme=None,
        axe=False,
        timeout=120,
        html=None,
    ):
        nonlocal n
        n += 1
        root = tmp_path / f"site{n}" / "jobs"
        url = write_site(
            root,
            days,
            before=before,
            script=script,
            hash_=hash,
            page=page,
            files=files,
            ready=ready,
            axe=axe,
            html=html,
        )
        return result_of(chrome_dom(url, tmp_path / f"profile{n}", window=window, scheme=scheme, timeout=timeout))

    return run


@pytest.fixture(name="job")
def job_fixture():
    return job
