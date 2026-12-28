"""Accessibility (#26): axe-core on every page, dialog, menu and popover, in the light and
the dark theme, plus the keyboard and screen-reader behaviour axe can't see (focus moving
into dialogs and back, the calendar grid, the More menu, chip meanings without colour,
the single-key shortcuts switch). Made-up data only; axe-core is loaded into the sandbox
copy of each page by the harness (tests/vendor/), never into the pages a user gets."""

import json

import pytest

from rtk_core.testing import sandbox
from rtk_outputs.settings_data import settings_data

pytestmark = pytest.mark.slow

D1, D2 = "2026-01-04", "2026-01-05"
HEADER = "company,role,salary,applied,updated,status,url"


def rich_days(job):
    """A day with every kind of card: applied before, warnings, lacking skills, a less
    preferred job, a green-card ad label, flags, a note-able job; and an earlier day."""
    return {
        D1: [
            job(id="z", title="Older Engineer", company="Hooli", posted_at=f"{D1}T09:00:00", found_at=f"{D1}T10:00:00")
        ],
        D2: {
            "day": D2,
            "jobs": [
                job(
                    id="a",
                    title="Staff Frontend Engineer",
                    score=82,
                    is_new=True,
                    salary="$150K-$180K",
                    salary_low=150000,
                    salary_high=180000,
                    lacking_skills=["Elixir"],
                    skills=["React", "TypeScript", "Elixir", "Azure"],
                    my_skills=["React", "TypeScript"],
                    flags=["Azure"],
                    warnings=[{"stacks": ["Go"], "reason": "named alongside", "line": "Go or Python"}],
                    applied={
                        "current": False,
                        "name": "Acme Corp",
                        "when": "Jan 2025",
                        "status": "Rejected",
                        "role": "Engineer",
                        "count": 1,
                        "history": ["Jan 2025 · Engineer · Rejected"],
                        "this_job": False,
                    },
                    labor_cert={"level": "possible", "signals": ["in the job offered"]},
                    research=[["Glassdoor", "https://example.com/g"]],
                    description="Build the UI.\nReact and TypeScript.",
                    posted_at=f"{D2}T08:00:00",
                    found_at=f"{D2}T10:00:00",
                    signals={
                        "ratings": [
                            {
                                "source": "Glassdoor",
                                "rating": 4.1,
                                "reviews": 200,
                                "checked": "Jan 2026",
                                "stale": False,
                                "low": False,
                                "url": "https://example.com/r",
                                "notes": "",
                            }
                        ],
                        "layoffs": None,
                    },
                ),
                job(id="b", title="Backend Engineer", company="Globex", score=55, posted_at=f"{D2}T07:00:00"),
                job(
                    id="c",
                    title="Platform Engineer",
                    company="Initech",
                    score=48,
                    status="less",
                    less_preferred=["Java required: “Java 11+”"],
                    has_required_section=False,
                    posted_at=f"{D2}T06:00:00",
                ),
            ],
            "runs": [
                {
                    "at": "09:00",
                    "days": 1,
                    "pages": 2,
                    "listed": 30,
                    "seconds": 40,
                    "new": 3,
                    "seen_before": 1,
                    "status": "done",
                }
            ],
            "errors": ["09:01 https://example.com/jobs/x: connection reset"],
            "live": None,
        },
    }


APPS = {
    "rows": [
        {
            "company": "Acme Corp",
            "role": "Engineer",
            "salary": "$150K-$180K",
            "applied": "2025-12-01",
            "updated": "",
            "status": "Pending",
            "url": "https://example.com/jobs/a",
            "_n": 1,
        },
        {
            "company": "Globex",
            "role": "Senior Engineer",
            "salary": "",
            "applied": "2025-11-01",
            "updated": "2025-11-20",
            "status": "Interviewing",
            "url": "",
            "_n": 2,
        },
        {
            "company": "Initech",
            "role": "Staff Engineer",
            "salary": "",
            "applied": "2025-10-01",
            "updated": "2025-10-15",
            "status": "Rejected",
            "url": "",
            "_n": 3,
        },
    ],
    "header": HEADER.split(","),
    "exists": True,
    "files": {
        "applications": "reference/applications.csv",
        "rating": "reference/company-ratings.csv",
        "layoff": "reference/layoffs/manual.csv",
    },
    "rules": {
        "stale_pending_days": 30,
        "stale_pending_statuses": ["Pending"],
        "stale_pending_label": "Not followed up",
        "stale_interview_days": 28,
        "stale_interview_label": "Interviews ended",
    },
    "generated": D2,
}
INDEX_FILES = {
    "data/applications.js": f"window.JOBWATCH = window.JOBWATCH || {{}}; JOBWATCH.applications = {json.dumps(APPS)};\n",
}

# Each state: how to get there and what to check (null = the whole page). Every state
# is reached from the plain Jobs view, checked, and closed again (Escape + reset).
INDEX_STATES = r"""
const STATES = [
  ["jobs", async () => null],
  ["filters", async () => { T.click("#openfilters"); return "#filterdlg, dialog[open]"; }],
  ["views", async () => { T.click("#openviews"); return "dialog[open]"; }],
  ["companies", async () => { T.click("#opencompanies"); return "dialog[open]"; }],
  ["to save", async () => { openLog(); return "dialog[open]"; }],
  ["shortcuts", async () => { T.click("#openkeys"); return "dialog[open]"; }],
  ["compare", async () => { toggleCompare(JOBS.get("a")); toggleCompare(JOBS.get("b"));
    T.click("#cmpopen"); return "dialog[open]"; }],
  ["more menu", async () => { const d = T.$('#main .card[data-id="a"] details.moremenu'); d.open = true; return d; }],
  ["note editor", async () => { editNote(JOBS.get("a"), T.$('#main .card[data-id="a"]'));
    await T.wait('#main .card[data-id="a"] .noteedit, #main .card[data-id="a"] textarea, #main .card[data-id="a"] input');
    return '#main .card[data-id="a"]'; }],
  ["calendar", async () => { openCal(); await T.wait("#calpop:not(.hidden)"); return "#calpop"; }],
  ["applications", async () => { location.hash = "#applications"; await T.wait("#main table, #main .apps, #main h1");
    await T.sleep(50); return null; }],
  ["files", async () => { location.hash = "#files"; await T.wait("#filesbody"); return null; }],
];
async function reset() {
  for (const d of document.querySelectorAll("dialog[open]")) d.close();
  document.querySelectorAll("details[open]").forEach(d => { d.open = false; });
  if (typeof closeCal === "function") try { closeCal(); } catch (e) { /* not open */ }
  if (typeof clearCompare === "function") clearCompare();
  if (location.hash !== "#THEDAY") { location.hash = "#THEDAY"; await T.wait('#main .card[data-id="a"]'); }
  await T.sleep(30);
}
const out = {};
for (const [name, go] of STATES) {
  await reset();
  const ctx = await go();
  await T.sleep(60);
  out[name] = await T.axe(typeof ctx === "string" ? T.$(ctx) : ctx || document);
}
await reset();
return out;
""".replace("THEDAY", D2)


def prefs_files(tmp_path):
    settings = settings_data(sandbox(tmp_path), {"React": 3, "TypeScript": 2})
    return {
        "data/settings.js": f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.settings = {json.dumps(settings)};\n"
    }


PREFS_STATES = r"""
const STATES = [
  ["preferences", async () => null],
  ["new profile", async () => { openNew(); return "#newdlg"; }],
  ["regex tester", async () => { const b = T.$$("button").find(x => /Test/.test(x.textContent));
    if (!b) throw new Error("no Test button"); b.click(); await T.wait("#rxdlg[open]"); return "#rxdlg"; }],
  ["review and save", async () => { setPending("skills", "skill_points_each", 7); updatePending();
    openReview(); await T.wait("#savedlg[open]"); return "#savedlg"; }],
];
async function reset() {
  for (const d of document.querySelectorAll("dialog[open]")) d.close();
  await T.sleep(30);
}
const out = {};
for (const [name, go] of STATES) {
  await reset();
  const ctx = await go();
  await T.sleep(60);
  out[name] = await T.axe(typeof ctx === "string" ? T.$(ctx) : ctx || document);
}
return out;
"""


def describe(found):
    lines = []
    for state, violations in found.items():
        for v in violations:
            lines.append(f"{state}: {v['impact']} {v['id']} ({v['count']}×): {v['help']}")
            lines += [f"    {n['target']} — {n['summary'][:160]}" for n in v["nodes"][:3]]
    return "\n".join(lines)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_results_pages_have_no_serious_axe_findings(run_page, job, scheme):
    found = run_page(rich_days(job), INDEX_STATES, hash=D2, files=INDEX_FILES, scheme=scheme, axe=True, timeout=120)
    assert not any(found.values()), "axe found (" + scheme + "):\n" + describe(found)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_preferences_page_has_no_serious_axe_findings(run_page, job, tmp_path, scheme):
    found = run_page(
        {D2: [job()]},
        PREFS_STATES,
        page="preferences.html",
        files=prefs_files(tmp_path),
        ready="#prefs[data-ready]",
        scheme=scheme,
        axe=True,
        timeout=120,
    )
    assert not any(found.values()), "axe found (" + scheme + "):\n" + describe(found)


def test_dark_scheme_really_applies(run_page, job):
    """The harness's scheme switch reaches the page (else the dark checks prove nothing)."""
    bg = "return getComputedStyle(document.body).backgroundColor;"
    light = run_page({D2: [job()]}, bg, hash=D2, scheme="light")
    dark = run_page({D2: [job()]}, bg, hash=D2, scheme="dark")
    assert light != dark


# ------------------------------------------------- what axe can't see: behaviour
def test_dialog_takes_focus_and_gives_it_back_to_its_opener(run_page, job):
    got = run_page(
        rich_days(job),
        """
        const opener = T.$("#openfilters"); opener.focus(); opener.click();
        await T.wait("dialog[open]");
        const inside = document.activeElement.closest("dialog[open]") !== null;
        const closeFocused = document.activeElement.getAttribute("aria-label") === "Close";
        T.$("dialog[open]").close();  // what Escape does on a modal dialog
        await T.wait(() => !T.$("dialog[open]"));
        await T.sleep(30);
        return {inside, closeFocused, back: document.activeElement === opener};
        """,
        hash=D2,
        files=INDEX_FILES,
    )
    assert got == {"inside": True, "closeFocused": False, "back": True}


def test_calendar_is_a_grid_of_rows_with_labelled_days(run_page, job):
    got = run_page(
        rich_days(job),
        """
        openCal(); await T.wait("#calpop:not(.hidden)");
        const grid = T.$("#calpop [role=grid]");
        const rows = [...grid.children].filter(r => r.getAttribute("role") === "row");
        const heads = T.$$("#calpop [role=columnheader]").map(x => x.textContent);
        const day = T.$('#calpop [data-day="DAY"]');
        return {rowsOnly: rows.length === grid.children.length, heads, sevenEach: rows.every(r => r.children.length === 7),
                label: day.getAttribute("aria-label"), selected: day.getAttribute("aria-selected"),
                countHidden: day.querySelector(".cn") ? day.querySelector(".cn").getAttribute("aria-hidden") : "none",
                focused: document.activeElement.closest("#calpop") !== null};
        """.replace("DAY", D2),
        hash=D2,
        files=INDEX_FILES,
    )
    assert got["rowsOnly"] and got["sevenEach"] and got["heads"] == ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    # no posting-day index in this sandbox: the day says it has data rather than a count
    assert got["label"].startswith("5 · Mon, Jan 5, ") and ("job" in got["label"] or "has data" in got["label"])
    assert got["selected"] == "true"
    assert got["countHidden"] in ("true", "none") and got["focused"]


def test_more_menu_keyboard_escape_and_arrows(run_page, job):
    got = run_page(
        rich_days(job),
        """
        const d = T.$('#main .card[data-id="a"] details.moremenu'), sum = d.querySelector("summary");
        sum.focus(); d.open = true;
        const key = k => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true}));
        key("ArrowDown"); const first = document.activeElement.textContent.trim();
        key("ArrowDown"); const second = document.activeElement.textContent.trim();
        key("End"); const last = document.activeElement.textContent.trim();
        key("Escape");
        return {first, second, moved: first !== second, last, closed: !d.open, back: document.activeElement === sum};
        """,
        hash=D2,
        files=INDEX_FILES,
    )
    assert got["moved"] and got["first"] == "Saved posting" and got["closed"] and got["back"]


def test_single_key_shortcuts_can_be_turned_off(run_page, job):
    got = run_page(
        rich_days(job),
        """
        T.key("j"); const on = CURSOR;
        T.click("#openkeys"); await T.wait("#keyson");
        const box = T.$("#keyson"); const wasOn = box.checked;
        box.click(); T.$("dialog[open]").close();
        CURSOR = null; T.key("j");
        const off = CURSOR;
        return {on, wasOn, off, stored: T.ls("jobwatch.shortcuts.off")};
        """,
        hash=D2,
        files=INDEX_FILES,
    )
    assert got["on"] == "a" and got["wasOn"] is True and got["off"] is None and got["stored"] is True


def test_live_run_is_announced_by_phase_not_every_count(run_page, job):
    got = run_page(
        rich_days(job),
        """
        const said = [];
        const live = (phase, done) => { DATA.live = {running: true, phase, done, total: 40, title_matches: 3,
          started: "09:00", updated: new Date().toISOString()}; liveBanner(); said.push(T.text("#livesay")); };
        live("listing", 1); live("listing", 2); live("listing", 3); live("checking", 1); live("checking", 9);
        return {said, banner: T.text("#livetext"), bannerLive: T.$("#live").getAttribute("aria-live")};
        """,
        hash=D2,
        files=INDEX_FILES,
    )
    distinct = [s for i, s in enumerate(got["said"]) if i == 0 or s != got["said"][i - 1]]
    assert len(distinct) == 2 and "listing" in distinct[0] and "40 job pages" in distinct[1]
    assert got["bannerLive"] is None and "9 of 40" in got["banner"]


def test_chip_meanings_are_in_text_and_skip_link_reaches_main(run_page, job):
    got = run_page(
        rich_days(job),
        """
        const card = T.$('#main .card[data-id="a"]');
        const chip = cls => { const c = card.querySelector(".chip." + cls); return c ? c.textContent.replace(/\\s+/g, " ").trim() : null; };
        const skip = T.$("a.skip");
        return {mine: chip("mine"), lack: chip("lack"), flag: chip("flag"), skip: skip && skip.getAttribute("href"),
                main: T.$("main#main") !== null};
        """,
        hash=D2,
        files=INDEX_FILES,
    )
    assert got["mine"].endswith("(your skill)") and got["lack"].endswith("(a stack you lack)")
    assert got["flag"].endswith("(flagged in your config)") and got["skip"] == "#main" and got["main"]


# ----------------------------------------------------------------- theme switch
THEME_STATE = """
return {theme: document.documentElement.getAttribute("data-theme"),
        checked: (T.$("[data-theme-switch] input:checked") || {}).value,
        bg: getComputedStyle(document.body).backgroundColor,
        stored: (() => { try { return localStorage.getItem("rtk.theme"); } catch (e) { return "blocked"; } })()};
"""
SEED = 'try { localStorage.setItem("rtk.theme", "%s"); } catch (e) {}'


def test_theme_switch_sets_and_keeps_the_choice(run_page, job):
    got = run_page(
        rich_days(job),
        """
        const pick = v => T.$(`[data-theme-switch] input[value=${v}]`).click();
        pick("dark"); const dark = document.documentElement.getAttribute("data-theme");
        const stored = localStorage.getItem("rtk.theme");
        pick("system");
        return {dark, stored, system: document.documentElement.getAttribute("data-theme"), after: localStorage.getItem("rtk.theme"),
                group: T.$("[data-theme-switch] [role=radiogroup]").getAttribute("aria-label")};
        """,
        hash=D2,
        files=INDEX_FILES,
        scheme="light",
    )
    assert got == {"dark": "dark", "stored": "dark", "system": None, "after": None, "group": "Theme"}


@pytest.mark.parametrize("page", ["index.html", "preferences.html"])
def test_stored_theme_applies_on_every_page_and_overrides_the_system(run_page, job, tmp_path, page):
    if page == "index.html":
        kw = {"hash": D2, "files": INDEX_FILES}
    else:
        kw = {"page": page, "ready": "#prefs[data-ready]", "files": prefs_files(tmp_path)}
    sys_light = run_page({D2: [job()]}, THEME_STATE, scheme="light", **kw)
    sys_dark = run_page({D2: [job()]}, THEME_STATE, scheme="dark", **kw)
    forced_light = run_page({D2: [job()]}, THEME_STATE, scheme="dark", before=SEED % "light", **kw)
    forced_dark = run_page({D2: [job()]}, THEME_STATE, scheme="light", before=SEED % "dark", **kw)
    assert sys_light["theme"] is None and sys_light["checked"] == "system" and sys_light["bg"] != sys_dark["bg"]
    assert (
        forced_light["theme"] == "light"
        and forced_light["bg"] == sys_light["bg"]
        and forced_light["checked"] == "light"
    )
    assert forced_dark["theme"] == "dark" and forced_dark["bg"] == sys_dark["bg"] and forced_dark["checked"] == "dark"


def test_blocked_storage_means_system_theme_and_no_errors(run_page, job):
    blocked = """
    Object.defineProperty(window, "localStorage", {configurable: true, get() { throw new DOMException("blocked", "SecurityError"); }});
    window.__errs = []; addEventListener("error", e => __errs.push(String(e.message)));
    """
    got = run_page(
        {D2: [job()]},
        THEME_STATE.replace("return {", "return {errs: window.__errs, "),
        hash=D2,
        before=blocked,
        scheme="dark",
    )
    assert got["theme"] is None and got["checked"] == "system" and got["stored"] == "blocked" and got["errs"] == []


@pytest.mark.parametrize("forced, scheme", [("dark", "light"), ("light", "dark")])
def test_axe_passes_with_each_forced_theme(run_page, job, forced, scheme):
    found = run_page(
        rich_days(job),
        "return {jobs: await T.axe(document)};",
        hash=D2,
        files=INDEX_FILES,
        before=SEED % forced,
        scheme=scheme,
        axe=True,
        timeout=120,
    )
    assert not found["jobs"], describe(found)
