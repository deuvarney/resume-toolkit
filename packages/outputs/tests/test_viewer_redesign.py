"""Results page redesign (#92): the date calendar, page tabs, the Files page, card
actions, dialogs, Applications status groups and narrow screens. Made-up data only."""

import json

import pytest

from rtk_core.testing import sandbox
from rtk_outputs.settings_data import settings_data

pytestmark = pytest.mark.slow

HEADER = "company,role,salary,applied,updated,status,url"
# A fake home folder (as in test_viewer_applications.py): FAKE.files maps paths to text.
FAKE_FS = r"""
window.FAKE = {files: %s, pick: "", writes: 0};
function fakeFile(path) {
  return {kind: "file", name: path.split("/").at(-1),
    queryPermission: async () => "granted", requestPermission: async () => "granted",
    getFile: async () => ({text: async () => {
      if (!(path in FAKE.files)) throw new DOMException("gone", "NotFoundError");
      return FAKE.files[path]; }}),
    createWritable: async () => { let buf = "";
      return {write: async t => { buf += t; }, close: async () => { FAKE.files[path] = buf; FAKE.writes++; }}; }};
}
function fakeDir(prefix) {
  return {kind: "directory", name: prefix ? prefix.split("/").filter(Boolean).at(-1) : "user",
    queryPermission: async () => "granted", requestPermission: async () => "granted",
    getDirectoryHandle: async (n, o = {}) => {
      const p = prefix + n + "/";
      if (!o.create && !Object.keys(FAKE.files).some(k => k.startsWith(p))) throw new DOMException("no", "NotFoundError");
      return fakeDir(p); },
    getFileHandle: async (n, o = {}) => {
      const p = prefix + n;
      if (!(p in FAKE.files)) { if (!o.create) throw new DOMException("no", "NotFoundError"); FAKE.files[p] = ""; }
      return fakeFile(p); }};
}
window.showDirectoryPicker = async () => fakeDir("");
window.showOpenFilePicker = async () => [fakeFile(FAKE.pick)];
"""


def fake_fs(files):
    return FAKE_FS % json.dumps(files)


def snapshot(rows):
    data = {
        "rows": rows,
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
        "generated": "2026-01-04",
    }
    return f"window.JOBWATCH = window.JOBWATCH || {{}}; JOBWATCH.applications = {json.dumps(data)};\n"


def row(company, role, applied, status, n=1):
    return {
        "company": company,
        "role": role,
        "salary": "",
        "applied": applied,
        "updated": "",
        "status": status,
        "url": "",
        "_n": n,
    }


D1, D2, D3 = "2026-01-03", "2026-01-04", "2026-01-05"
POSTED = {D1: {D1: 1}, D3: {D2: 1, D3: 2}}  # data/dates.json: found day -> {posting day: cards}
SEED = f"window.JOBWATCH = window.JOBWATCH || {{}}; JOBWATCH.posted = {json.dumps(POSTED)};"


def days(job):
    return {
        D1: [
            job(
                id="a",
                title="Alpha Engineer",
                company="Acme Corp",
                posted_at=f"{D1}T09:00:00",
                found_at=f"{D1}T10:00:00",
            )
        ],
        D3: [
            job(id="b", title="Beta Engineer", company="Globex", posted_at=f"{D2}T09:00:00", found_at=f"{D3}T10:00:00"),
            job(
                id="c", title="Gamma Engineer", company="Initech", posted_at=f"{D3}T08:00:00", found_at=f"{D3}T10:00:00"
            ),
        ],
    }


CELLS = """
const cells = () => Object.fromEntries(T.$$("#calpop .cal-day[data-day]")
  .filter(b => b.querySelector(".dot"))
  .map(b => [b.dataset.day, {n: (b.querySelector(".cn") || {}).textContent || "", fresh: b.classList.contains("new"),
                              sel: b.classList.contains("sel")}]));
const day = d => T.$(`#calpop .cal-day[data-day="${d}"]`);
const ctrlClick = el => el.dispatchEvent(new MouseEvent("click", {bubbles: true, ctrlKey: true}));
"""


# ---------------------------------------------------------------- calendar
def test_calendar_dots_count_jobs_and_mark_the_newest_run(run_page, job):
    got = run_page(
        days(job),
        CELLS
        + """
        T.click("#datebtn");
        const found = cells();
        T.$("#groupby").value = "posted"; T.$("#groupby").dispatchEvent(new Event("input"));
        await T.wait(() => location.hash.includes("2026-01-05") && !location.hash.includes("by=found"));
        T.click("#datebtn");  // changing Group by shows the day again, which closes the calendar
        await T.wait(() => T.$('#calpop .cal-day[data-day="2026-01-04"] .dot'));
        const posted = cells();
        return {found, posted, open: !T.$("#calpop").classList.contains("hidden"),
                label: day("2026-01-05").getAttribute("aria-label")};
        """,
        before=SEED,
        hash=f"{D3}&by=found",
    )
    assert got["open"]
    assert got["found"] == {
        D1: {"n": "1", "fresh": False, "sel": False},
        D3: {"n": "3", "fresh": True, "sel": True},  # the shown day is selected; newest run marked
    }
    assert got["posted"] == {
        D1: {"n": "1", "fresh": False, "sel": False},
        D2: {"n": "1", "fresh": True, "sel": False},
        D3: {"n": "2", "fresh": True, "sel": True},
    }
    # the shown text first (day number, count), then the date: "5 2 · Mon, Jan 5, 2 jobs, …"
    assert got["label"].startswith("5 2 · Mon, Jan 5, ") and "jobs" in got["label"]


def test_calendar_range_and_multi_select_go_in_the_url(run_page, job):
    got = run_page(
        days(job),
        CELLS
        + """
        T.click("#datebtn");
        T.click(day("2026-01-03"));
        const stillOpen = !T.$("#calpop").classList.contains("hidden");  // picking a day doesn't close it
        T.click(day("2026-01-05"));
        const rangeText = T.text("#calsel");
        T.click("#calgo");
        await T.wait(() => location.hash.startsWith("#2026-01-03..2026-01-05"));
        await T.wait(() => T.ids().length === 3);
        const range = {hash: location.hash, ids: T.ids().sort(), label: T.text("#datelabel")};
        T.click("#datebtn");
        T.click(day("2026-01-03")); ctrlClick(day("2026-01-05"));
        T.click("#calgo");
        await T.wait(() => location.hash.startsWith("#2026-01-03,2026-01-05"));
        await T.wait(() => T.text("#datelabel") === "Jan 3, Jan 5");
        return {stillOpen, rangeText, range, list: {hash: location.hash, ids: T.ids().sort(), title: T.text("#title")},
                menu: [...T.$("#day").options].map(o => o.value)};
        """,
        before=SEED,
        hash=f"{D3}&by=found",
    )
    assert got["stillOpen"] is True
    assert got["rangeText"].startswith("Jan 3 – Jan 5 · 2 days with data · 4 jobs")
    assert got["range"] == {"hash": f"#{D1}..{D3}&by=found", "ids": ["a", "b", "c"], "label": "Jan 3 – Jan 5"}
    assert got["list"]["hash"] == f"#{D1},{D3}&by=found" and got["list"]["ids"] == ["a", "b", "c"]
    assert got["list"]["title"].startswith("Job matches · Jan 3, Jan 5")
    assert f"{D1},{D3}" in got["menu"]  # the hidden key list keeps it, as for ranges


def test_a_list_of_days_opens_from_the_url_and_dedupes_jobs(run_page, job):
    got = run_page(
        days(job),
        "await T.wait(() => T.ids().length); return {ids: T.ids().sort(), label: T.text('#datelabel')};",
        before=SEED,
        hash=f"{D1},{D3},{D1}&by=found",
    )
    assert got == {"ids": ["a", "b", "c"], "label": "Jan 3, Jan 5"}


def test_calendar_keyboard_presets_and_escape(run_page, job):
    got = run_page(
        days(job),
        CELLS
        + """
        T.click("#datebtn");
        const start = document.activeElement.dataset.day;
        T.key("ArrowLeft"); const left = document.activeElement.dataset.day;
        T.key("ArrowUp"); const up = document.activeElement.dataset.day;  // no data before January: stays
        T.key("Enter");
        const picked = day("2026-01-04").classList.contains("sel");
        T.key("Enter");
        await T.wait(() => location.hash.startsWith("#2026-01-04"));
        const hash1 = location.hash;
        T.click("#datebtn");
        T.key("Escape");
        const closed = T.$("#calpop").classList.contains("hidden");
        T.click("#datebtn");
        T.click('#calpop [data-preset="Last 7 days"]');
        await T.wait(() => location.hash.startsWith("#last7"));
        return {start, left, up, picked, hash1, closed, last7: location.hash, label: T.text("#datelabel")};
        """,
        before=SEED,
        hash=f"{D3}&by=found",
    )
    assert (got["start"], got["left"], got["up"]) == (D3, D2, D2)
    assert got["picked"] is True  # 01-04 has no found-day data (no dot), but it can be picked
    assert got["hash1"].startswith(f"#{D2}") and got["closed"]
    assert got["last7"].startswith("#last7") and got["label"] == "Last 7 days"


# ---------------------------------------------------------------- tabs and the Files page
def test_tabs_switch_between_jobs_applications_and_files(run_page, job):
    got = run_page(
        days(job),
        """
        const cur = () => ["tab-jobs", "tab-apps", "tab-files"].filter(id => T.$("#" + id).getAttribute("aria-current") === "page");
        const out = {start: cur()};
        T.click("#tab-apps"); await T.wait("#apps");
        out.apps = {cur: cur(), hash: location.hash, toolbar: getComputedStyle(T.$("#q")).display};
        T.click("#tab-files"); await T.wait("#filesbody");
        out.files = {cur: cur(), hash: location.hash, rows: T.$$("#filesbody tr[data-kind]").map(r => r.dataset.kind)};
        T.click("#tab-jobs"); await T.wait("#main .card.job");
        out.back = {cur: cur(), hash: location.hash};
        return out;
        """,
        hash=f"{D3}&by=found",
    )
    assert got["start"] == ["tab-jobs"]
    assert got["apps"] == {"cur": ["tab-apps"], "hash": "#applications", "toolbar": "none"}
    assert got["files"]["cur"] == ["tab-files"] and got["files"]["hash"] == "#files"
    assert got["files"]["rows"] == ["applications", "rating", "layoff", "pagedata", "config"]
    assert got["back"]["cur"] == ["tab-jobs"] and got["back"]["hash"].startswith(f"#{D3}")


def test_files_page_lists_every_file_with_its_status(run_page, job):
    log = f"{HEADER}\nAcme Corp,Engineer,,2025-12-01,,Pending,\n"
    got = run_page(
        days(job),
        """
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        location.hash = "files";
        await T.wait(() => T.$('#filesbody tr[data-kind="config"][data-state="ok"]'));
        const st = Object.fromEntries(T.$$("#filesbody tr[data-kind]").map(r =>
          [r.dataset.kind, {state: r.dataset.state, status: r.querySelector(".status").textContent, check: r.querySelector(".hdr").textContent}]));
        return {st, home: T.text("#homecard"), read: T.$('#filesbody tr[data-kind="applications"] .times').textContent};
        """,
        before=fake_fs({"toolkit.toml": "config_version = 1\n", "reference/applications.csv": log}),
    )
    st = got["st"]
    assert st["applications"]["state"] == "ok" and st["applications"]["check"] == "✓ header OK"
    assert st["applications"]["status"].startswith("Connected") and "via the folder" in st["applications"]["status"]
    assert st["rating"]["state"] == "missing" and "created with the first row" in st["rating"]["status"]
    assert st["layoff"]["state"] == "missing"
    assert st["config"]["state"] == "ok" and st["config"]["check"].startswith("TOML")
    assert st["pagedata"]["state"] in ("ok", "none")
    assert "“user”" in got["home"] and "connected" in got["home"]
    assert "read never" not in got["read"]  # this browser just read it


def test_restore_asks_first_then_backs_up_the_current_text(run_page, job):
    log = f"{HEADER}\nAcme Corp,Engineer,,2025-12-01,,Pending,\n"
    added = "Initech,Developer,,2026-01-02,,Pending,\n"
    got = run_page(
        days(job),
        f"""
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        await changeFile("applications", t => t + {json.dumps(added)});
        const changed = FAKE.files["reference/applications.csv"];
        openFiles();
        await T.wait('#filesbody tr[data-kind="applications"] [data-act=restore]');
        window.__asked = 0; window.confirm = () => (++window.__asked, false);
        T.click('#filesbody tr[data-kind="applications"] [data-act=restore]');
        await T.wait(() => window.__asked === 1);  // asked (and said no) before anything was written
        await T.sleep(100);
        const kept = FAKE.files["reference/applications.csv"];
        window.confirm = () => (++window.__asked, true);
        T.click('#filesbody tr[data-kind="applications"] [data-act=restore]');
        await T.wait(() => FAKE.files["reference/applications.csv"] !== changed);
        return {{changed, kept, restored: FAKE.files["reference/applications.csv"], asked: window.__asked,
                 versions: BACKUPS.applications.map(b => b.text)}};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    assert got["changed"] == log + added
    assert got["kept"] == log + added  # "no": nothing written
    assert got["restored"] == log and got["asked"] == 2
    assert got["versions"] == [log, log + added]  # the text before the restore is kept too


def test_old_entry_points_open_the_files_page(run_page, job):
    got = run_page(
        days(job),
        """
        openLog();
        const link = T.$$("#logbody .mode button").find(b => /files/i.test(b.textContent));
        T.click(link);
        await T.wait("#filesbody");
        const fromLog = {hash: location.hash, open: !!document.querySelector("dialog[open]")};
        T.click("#tab-apps"); await T.wait("#apps-files");
        T.click("#apps-files"); await T.wait("#filesbody");
        return {fromLog, fromApps: location.hash};
        """,
        before=snapshot([row("Acme Corp", "Engineer", "2025-12-01", "Pending")]),
        hash=f"{D3}&by=found",
    )
    assert got["fromLog"] == {"hash": "#files", "open": False}
    assert got["fromApps"] == "#files"


def test_preferences_page_sees_the_same_folder_connection(run_page, tmp_path):
    settings = settings_data(sandbox(tmp_path), {"React": 1})
    data_files = lambda: {  # noqa: E731
        "data/settings.js": f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.settings = {json.dumps(settings)};\n"
    }
    got = run_page(
        {D3: []},
        """
        await connectFolder();
        await T.wait(() => /connected/.test(T.text("#conn")));
        return {conn: T.text("#conn"), files: T.$("#openfilespage").getAttribute("href")};
        """,
        page="preferences.html",
        files=data_files(),
        before=FAKE_FS % json.dumps({"toolkit.toml": "config_version = 1\n"}),
    )
    assert "toolkit.toml connected" in got["conn"] and got["files"] == "index.html#files"


# ---------------------------------------------------------------- cards and dialogs
def test_card_has_labeled_actions_and_a_more_menu(run_page, job):
    got = run_page(
        {
            D3: [
                job(
                    id="a",
                    description="## About\\nWe build things.",
                    score=72,
                    score_why=[
                        "+30 your stack in the posting: React",
                        "+12 salary not listed (neutral)",
                        "+24 stack barely named (neutral; 2 tools named) (also: CI/CD, AI)",
                        "−10 applied before (Jan 2025)",
                    ],
                )
            ]
        },
        """
        const c = T.$("#main .card.job");
        const labeled = [...c.querySelectorAll(".acts > .btn, .acts > details > summary")].map(b => b.textContent.trim());
        const more = c.querySelector("details.moremenu");
        more.open = true;
        const items = [...more.querySelectorAll(".pop > button, .pop > a, .pop > details > summary")]
          .filter(b => b.tagName === "SUMMARY" || !b.closest(".snoozemenu")).map(b => b.textContent.trim());
        T.click(more.querySelector(".cmp"));
        return {labeled, items, why: [...c.querySelectorAll(".why .r")].map(r => r.textContent),
                whyMore: c.querySelector(".why summary").textContent, cmp: T.text("#cmpcount"), score: c.querySelector(".scorebadge").textContent};
        """,
        hash=f"{D3}&by=found",
    )
    assert got["labeled"] == ["Open", "Description", "Prepare", "Note", "More"]  # Description is its own button (#demo)
    assert "Description" not in got["items"] and got["items"][:2] == ["Saved posting", "Compare"]
    assert (
        "Copy tailoring request" in got["items"] and got["items"][-1] == "Snooze company… (Acme Corp)"
    )  # the company is screen-reader text
    # whole labels, never cut mid-reason ("stack barely named", not "stack barely named (also")
    assert got["why"] == ["+30 your stack in the posting", "+24 stack barely named", "−10 applied before"]
    assert got["whyMore"] == "why this score (+1)"
    assert got["cmp"].startswith("1 job picked") and got["score"] == "★ 72"


def test_dialogs_focus_their_first_control_and_disable_an_idle_primary(run_page, job):
    got = run_page(
        {D3: [job(id="a")]},
        """
        openLog();
        const log = {focus: document.activeElement.className, done: T.$("#logdone").disabled, req: T.$("#logcopyreq").disabled};
        $("logdlg").close();
        T.click("#openfilters");
        // the first control is a dropdown: our button, beside the select that holds its value
        const filters = {focus: document.activeElement.parentElement.querySelector("select")?.id, close: document.activeElement.classList.contains("x"),
                         folds: T.$$("#filters details.fsec").length};
        $("filters").close();
        T.click("#openviews");
        return {log, filters, views: document.activeElement.id};
        """,
        hash=f"{D3}&by=found",
    )
    assert got["log"]["done"] is True and got["log"]["req"] is True
    assert "x" not in got["log"]["focus"].split()
    assert got["filters"] == {"focus": "f-score", "close": False, "folds": 8}
    assert got["views"] == "viewname"


def test_applications_statuses_are_grouped(run_page, job):
    rows = [
        row("Acme Corp", "Engineer", "2025-12-01", "Pending", n=1),
        row("Globex", "Staff Engineer", "2025-11-20", "Interviewing", n=2),
        row("Initech", "Developer", "2025-11-10", "HR Interview", n=3),
        row("Hooli", "Engineer", "2025-10-10", "Rejected", n=4),
        row("Umbrella", "Engineer", "2025-10-01", "Ghosted", n=5),
        row("Vandelay", "Engineer", "2025-09-01", "Interviewed → rejected", n=6),
    ]
    got = run_page(
        {D3: [job(id="a")]},
        """
        await T.wait("#apps-table tr.app-row");
        const groups = Object.fromEntries(T.$$("#apps-summary .agrp[data-g]").map(b => [b.dataset.g, b.textContent.trim()]));
        T.click('#apps-summary .agrp[data-g="closed"]');
        await T.wait(() => T.$$("#apps-table tr.app-row").length === 3);
        const closed = T.texts("#apps-table tr.app-row td:first-child").sort();
        const pills = T.$$("#apps-table select.app-status").map(s => s.dataset.g);
        return {groups, closed, pills};
        """,
        before=snapshot(rows),
        hash="applications",
    )
    g = got["groups"]
    assert g["all"] == "All 6" and g["active"].endswith("Active 1")
    assert g["interviewing"].endswith("Interviewing 2") and g["closed"].endswith("Closed 3")
    assert got["closed"] == ["Hooli", "Umbrella", "Vandelay"]
    assert got["pills"] == ["closed", "closed", "closed"]


# ---------------------------------------------------------------- narrow screens
def test_nothing_is_wider_than_a_narrow_screen(run_page, job):
    long = "Senior Staff Principal Software Engineer, Platform Infrastructure and Developer Experience (Remote, US)"
    got = run_page(
        {D3: [job(id="a", title=long, location="Remote - United States; Toronto; London; Berlin; Bangalore")]},
        """
        const wide = () => ({doc: document.documentElement.scrollWidth, win: innerWidth});
        const page = wide();
        T.click("#datebtn");
        const cal = wide();
        T.click("#tab-apps"); await T.wait("#apps");
        return {page, cal, apps: wide()};
        """,
        hash=f"{D3}&by=found",
        window=(500, 900),
    )
    for k in ("page", "cal", "apps"):
        assert got[k]["doc"] <= got[k]["win"], (k, got[k])


def test_description_button_toggles_the_description(run_page, job):
    got = run_page(
        {D3: [job(id="a", description="Acme builds tools for teams.")]},
        """
        const c = T.$("#main .card.job"), b = c.querySelector(".acts > .desc-toggle");
        const before = {open: b.getAttribute("aria-expanded"), body: !!c.querySelector(".desc-body:not(.hidden)")};
        T.click(b);
        const shown = {open: b.getAttribute("aria-expanded"), body: c.querySelector(".desc-body:not(.hidden)")?.textContent || ""};
        T.click(b);
        return {before, shown, after: {open: b.getAttribute("aria-expanded"), body: !!c.querySelector(".desc-body:not(.hidden)")}};
        """,
        hash=D3,
    )
    assert got["before"] == {"open": "false", "body": False}
    assert got["shown"]["open"] == "true" and "Acme builds tools" in got["shown"]["body"]
    assert got["after"] == {"open": "false", "body": False}
