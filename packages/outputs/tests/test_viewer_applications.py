"""Results page: connected CSV files (File System Access API, faked here), the
Applied page, and the Applied button's duplicate check. Made-up data only."""

import json

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"
HEADER = "company,role,salary,applied,updated,status,url"
GLOBEX = "Globex,Staff Engineer,,2025-11-20,,Interviewing,https://example.com/globex"

# A fake home folder: FAKE.files maps "reference/applications.csv" -> text.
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


def snapshot(rows, generated="2026-01-04"):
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
        "generated": generated,
    }
    return f"window.JOBWATCH = window.JOBWATCH || {{}}; JOBWATCH.applications = {json.dumps(data)};\n"


def row(company, role, applied, status, url="", updated="", salary="", n=1):
    return {
        "company": company,
        "role": role,
        "salary": salary,
        "applied": applied,
        "updated": updated,
        "status": status,
        "url": url,
        "_n": n,
    }


TODAY_JS = "const d = new Date(); const td = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;"


def test_marking_applied_writes_the_connected_log(run_page, job):
    log = f"{HEADER}\r\n{GLOBEX}\r\n"
    got = run_page(
        {DAY: [job(id="a", title="Senior Engineer", url="https://example.com/a")]},
        TODAY_JS
        + """
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        T.key("j"); T.key("a");
        await T.wait(() => FAKE.writes > 0);
        await T.wait(() => T.ls("jobwatch.marks").a.logged);
        return {text: FAKE.files["reference/applications.csv"], backups: Object.keys(FAKE.files).filter(k => k.includes(".bak-")),
                backup: FAKE.files["reference/applications.csv.bak-" + td.replace(/-/g, "")], toast: T.text("#toastmsg"),
                count: T.text("#logcount"), tab: T.text("#tab-apps-n"), td};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    td = got["td"]
    # the old bytes stay as they were (CRLF kept); the new row follows with the same line ending
    assert got["text"] == log + f"Acme Corp,Senior Engineer,,{td},,Pending,https://example.com/a\r\n"
    assert got["backup"] == log and len(got["backups"]) == 1
    assert "Added to reference/applications.csv" in got["toast"]
    assert got["count"] == "0"
    assert got["tab"] == "(2)"  # the tab counts the new row at once


def test_undo_restores_the_file(run_page, job):
    log = f"{HEADER}\n{GLOBEX}\n"
    got = run_page(
        {DAY: [job(id="a")]},
        """
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        T.key("j"); T.key("a");
        await T.wait(() => FAKE.writes > 0 && !$("toastundo").classList.contains("hidden"));
        T.click("#toastundo");
        await T.wait(() => FAKE.writes > 1);
        await T.wait(() => !T.ls("jobwatch.marks").a);
        return FAKE.files["reference/applications.csv"];
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    assert got == log


def test_already_logged_job_is_not_added_again(run_page, job):
    got = run_page(
        {DAY: [job(id="a", title="Staff Engineer (Remote)", company="Globex, Inc.", url="https://example.com/other")]},
        """
        T.key("j"); T.key("a");
        await T.wait(() => /Already logged/.test(T.text("#toastmsg") || ""));
        const out = {toast: T.text("#toastmsg"), count: T.text("#logcount"), logged: T.ls("jobwatch.marks").a.logged};
        T.click("#toastact");  // "Add anyway": a real re-application
        await T.wait(() => T.text("#logcount") === "1");
        out.after = T.text("#logcount");
        return out;
        """,
        before=snapshot([row("Globex", "Staff Engineer", "2025-11-20", "Interviewing", "https://example.com/globex")]),
    )
    assert got["toast"].startswith("Already logged on 2025-11-20 (Interviewing)")
    assert got["count"] == "0" and got["logged"] is True
    assert got["after"] == "1"


def test_copy_mode_without_the_api(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        T.key("j"); T.key("a");
        await T.wait(() => T.text("#logcount") === "1");
        T.click("#openlog");
        return {mode: T.$("#logbody .mode").dataset.mode, note: T.text("#logbody .mode"),
                writeHidden: T.$("#logwrite").classList.contains("hidden")};
        """,
        before="window.showOpenFilePicker = undefined; window.showDirectoryPicker = undefined;",
    )
    assert got["mode"] == "copy" and "can't write files" in got["note"]
    assert got["writeHidden"] is True


def test_a_file_with_the_wrong_header_is_not_connected(run_page, job):
    bad = "company,position,applied\nAcme Corp,Engineer,2026-01-01\n"
    got = run_page(
        {DAY: [job(id="a")]},
        """
        FAKE.pick = "elsewhere/apps.csv";
        await connectFile("applications");
        await T.wait(() => /Not connected/.test(T.text("#toastmsg") || ""));
        return {toast: T.text("#toastmsg"), connected: isConnected("applications"), text: FAKE.files["elsewhere/apps.csv"],
                writes: FAKE.writes};
        """,
        before=fake_fs({"elsewhere/apps.csv": bad}),
    )
    assert "has the header" in got["toast"] and "uv run applications --write" in got["toast"]
    assert got["connected"] is False and got["text"] == bad and got["writes"] == 0


def test_write_to_files_creates_a_missing_ratings_file(run_page, job):
    pending = [
        {
            "kind": "rating",
            "company": "Acme Corp",
            "source": "Glassdoor",
            "rating": "4.1",
            "reviews": "120",
            "checked": "2026-01-05",
            "url": "https://example.com/r",
            "notes": "",
            "saved": False,
        }
    ]
    got = run_page(
        {DAY: [job(id="a")]},
        """
        await connectFolder();
        await T.wait(() => isConnected("rating"));
        T.click("#openlog");
        await T.wait(() => !T.$("#logwrite").classList.contains("hidden"));
        T.click("#logwrite");
        await T.wait(() => FAKE.writes > 0);
        await T.wait(() => T.ls("jobwatch.pending")[0].saved);
        return FAKE.files["reference/company-ratings.csv"];
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": HEADER + "\n"})
        + f"localStorage.setItem('jobwatch.pending', {json.dumps(json.dumps(pending))});",
    )
    assert got == (
        "company,source,rating,reviews,checked,url,notes\nAcme Corp,Glassdoor,4.1,120,2026-01-05,https://example.com/r,\n"
    )


def test_an_added_rating_is_written_at_once_and_can_be_undone(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        await connectFolder();
        await T.wait(() => isConnected("rating"));
        T.click("#opencompanies");
        const open = await T.wait(() => T.$$("#cobody button").find(b => b.textContent === "Add…"));
        open.click();
        const box = T.$("#cobody .addbox");
        box.querySelector("input[type=number]").value = "4.1";
        [...box.querySelectorAll("button")].find(b => b.textContent === "Add rating").click();
        await T.wait(() => FAKE.writes > 0 && !$("toastundo").classList.contains("hidden"));
        const out = {text: FAKE.files["reference/company-ratings.csv"], saved: T.ls("jobwatch.pending")[0].saved,
                     toast: T.text("#toastmsg"), line: T.text("#cobody .queued"), waiting: T.text("#logcount")};
        T.click("#toastundo");
        await T.wait(() => T.ls("jobwatch.pending").length === 0);
        out.after = FAKE.files["reference/company-ratings.csv"];
        return out;
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": HEADER + "\n"}),
    )
    assert "Acme Corp,Glassdoor,4.1" in got["text"] and got["saved"] is True
    assert "added to reference/company-ratings.csv" in got["toast"] and got["line"] == "✓ Glassdoor 4.1"
    assert got["waiting"] == "0" and "Glassdoor" not in got["after"]


def test_add_anyway_writes_the_connected_log(run_page, job):
    log = f"{HEADER}\n{GLOBEX}\n"
    got = run_page(
        {DAY: [job(id="a", title="Staff Engineer", company="Globex", url="https://example.com/other")]},
        """
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        T.key("j"); T.key("a");
        await T.wait(() => /Already logged/.test(T.text("#toastmsg") || ""));
        T.click("#toastact");
        await T.wait(() => FAKE.writes > 0);
        await T.wait(() => T.ls("jobwatch.marks").a.logged);
        return {rows: FAKE.files["reference/applications.csv"].trim().split("\\n").length, count: T.text("#logcount")};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    assert got == {"rows": 3, "count": "0"}


@pytest.mark.parametrize("saved, shown", [(True, False), (False, True)])
def test_with_the_server_to_save_only_shows_what_is_left_unwritten(run_page, job, saved, shown):
    pending = [{"kind": "rating", "id": "r1", "company": "Acme Corp", "source": "Glassdoor", "rating": "4.1",
                "checked": "2026-01-05", "saved": saved}]  # fmt: skip
    got = run_page(
        {DAY: [job(id="a")]},
        "return T.$('#openlog').offsetParent !== null;",
        before="window.RTK_SERVER = {homePath: '/x'};"
        + f"localStorage.setItem('jobwatch.pending', {json.dumps(json.dumps(pending))});",
    )
    assert got is shown


def test_applied_page_changes_a_status_in_the_connected_file(run_page, job):
    log = f'{HEADER}\nAcme Corp,"Engineer, Platform",$150K,2025-12-01,,Pending,https://example.com/1\n{GLOBEX}\n'
    got = run_page(
        {DAY: [job(id="a")]},
        TODAY_JS
        + """
        await connectFolder();
        await T.wait(() => isConnected("applications"));
        location.hash = "applications";
        await T.wait("#apps-table tr.app-row");
        const sel = T.$$("#apps-table tr.app-row").find(tr => tr.textContent.includes("Acme")).querySelector("select.app-status");
        sel.value = "Rejected"; sel.dispatchEvent(new Event("change", {bubbles: true}));
        await T.wait(() => FAKE.writes > 0);
        return {text: FAKE.files["reference/applications.csv"], source: T.text("#window"), td,
                menu: T.$$("#day option").map(o => o.textContent), tab: T.text("#tab-apps"),
                current: T.$("#tab-apps").getAttribute("aria-current")};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    td = got["td"]
    assert got["text"] == (
        f'{HEADER}\nAcme Corp,"Engineer, Platform",$150K,2025-12-01,{td},Rejected,https://example.com/1\n{GLOBEX}\n'
    )
    assert got["source"].startswith("Live from reference/applications.csv")
    # Applications is a page tab now, not an entry in the Day menu
    assert got["tab"] == "Applications (2)" and got["current"] == "page"
    assert not any("Applications" in m for m in got["menu"])


def test_applied_page_copy_mode_follow_up_and_waiting_edit(run_page, job):
    rows = [
        row("Acme Corp", "Engineer", "2025-01-02", "Pending", "https://example.com/1", n=1),
        row("Globex", "Staff Engineer", "2025-11-20", "Rejected", n=2),
        row("Initech", "Frontend Engineer", "2025-12-30", "Recruiter contact", n=3),
    ]
    got = run_page(
        {DAY: [job(id="a")]},
        """
        await T.wait("#apps-table tr.app-row");
        const out = {rows: T.$$("#apps-table tr.app-row").length, summary: T.text("#apps-summary"),
                     source: T.text("#window"), hidden: getComputedStyle(T.$("#tiles")).display};
        T.click("#apps-follow");
        await T.wait(() => T.$$("#apps-table tr.app-row").length === 1);
        out.follow = T.texts("#apps-table tr.app-row td:first-child");
        const sel = T.$("#apps-table tr.app-row select.app-status");
        sel.value = "Interviewing"; sel.dispatchEvent(new Event("change", {bubbles: true}));
        await T.wait(() => T.text("#logcount") === "1");
        out.request = saveRequest();
        out.pending = T.ls("jobwatch.pending").filter(p => p.kind === "appedit").length;
        return out;
        """,
        before=snapshot(rows) + "window.showOpenFilePicker = undefined; window.showDirectoryPicker = undefined;",
        hash="applications",
    )
    assert got["rows"] == 3 and got["hidden"] == "none"
    assert "need a follow-up" in got["summary"] and "rough picture" in got["summary"]
    assert got["source"].startswith("From reference/applications.csv as of the last page rebuild (2026-01-04)")
    assert got["follow"] == ["Acme Corp"]  # Pending for a year; Recruiter contact isn't a stale status
    assert got["pending"] == 1
    assert "replace the row" in got["request"] and "Acme Corp,Engineer,,2025-01-02," in got["request"]
    assert ",Interviewing,https://example.com/1" in got["request"]


# ---------------------------------------------------- follow-ups (#68), interview stages (#69)
ACME = 'Acme Corp,"Engineer, Platform",$150K,2025-12-01,,Pending,https://example.com/1'
OPEN_APPS = """
await connectFolder();
await T.wait(() => isConnected("applications"));
location.hash = "applications";
await T.wait("#apps-table tr.app-row");
const rowOf = name => T.$$("#apps-table tr.app-row").find(tr => tr.textContent.includes(name));
const setVal = (el, v) => { el.value = v; el.dispatchEvent(new Event("change", {bubbles: true})); };
const file = () => FAKE.files["reference/applications.csv"];
// writes can be slow (browser storage for the backups), and the first change of the day
// also writes a backup copy: wait for the file's text to change, not for a write count
const changed = async before => { await T.wait(() => file() !== before, 15000); return file(); };
"""
NO_API = "window.showOpenFilePicker = undefined; window.showDirectoryPicker = undefined;"


def test_optional_columns_in_the_header(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        f"""
        const H = "{HEADER}";
        return [H + ",follow_up,stages\\n", H + ",stages\\n", H + ",notes\\n", H + ",stages,stages\\n"]
          .map(t => headerProblem("applications", t));
        """,
    )
    assert got[0] is None and got[1] is None
    assert "has the header" in got[2] and "has the header" in got[3]


def test_follow_up_date_adds_the_column_once_and_keeps_updated(run_page, job):
    log = f"{HEADER}\n{ACME}\n{GLOBEX}\n"
    got = run_page(
        {DAY: [job(id="a")]},
        OPEN_APPS
        + """
        let before = file();
        setVal(rowOf("Acme").querySelector("input.app-follow"), "2027-02-01");
        const one = await changed(before);
        await T.wait(() => rowOf("Acme").querySelector("button.fuclear"), 15000);
        setVal(rowOf("Globex").querySelector("input.app-follow"), "2027-03-01");
        const two = await changed(one);
        await T.wait(() => rowOf("Globex").querySelector("button.fuclear"), 15000);
        T.click(rowOf("Acme").querySelector("button.fuclear"));
        return {one, two, three: await changed(two)};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    assert got["one"] == f"{HEADER},follow_up\n{ACME},2027-02-01\n{GLOBEX}\n"  # `updated` untouched
    assert got["two"] == f"{HEADER},follow_up\n{ACME},2027-02-01\n{GLOBEX},2027-03-01\n"  # header once
    assert got["three"] == f"{HEADER},follow_up\n{ACME},\n{GLOBEX},2027-03-01\n"


def test_due_filter_count_suggestion_and_calendar_download(run_page, job):
    rows = [
        {
            **row("Acme Corp", "Engineer", "2025-12-01", "Pending", "https://example.com/1", n=1),
            "follow_up": "2026-01-02",
        },
        {**row("Globex", "Staff Engineer", "2025-11-20", "Interviewing", n=2), "follow_up": "2099-01-01"},
        row("Initech", "Frontend Engineer", "2025-01-02", "Pending", n=3),
    ]
    got = run_page(
        {DAY: [job(id="a")]},
        TODAY_JS
        + """
        await T.wait("#apps-table tr.app-row");
        const rowOf = name => T.$$("#apps-table tr.app-row").find(tr => tr.textContent.includes(name));
        const out = {summary: T.text("#apps-summary"), chip: rowOf("Acme").querySelector(".duechip").textContent,
                     globexChip: !!rowOf("Globex").querySelector(".duechip"),
                     suggest: rowOf("Initech").querySelector("button.fusuggest").dataset.date, td};
        T.click("#apps-due");
        await T.wait(() => T.$$("#apps-table tr.app-row").length === 1);
        out.due = T.texts("#apps-table tr.app-row td:first-child");
        T.click("#apps-ics");
        await T.wait(() => T.dl.length === 2);
        out.file = T.dl[1];
        out.ics = await T.dl[0].text();
        return out;
        """,
        before=snapshot(rows)
        + NO_API
        + "T.dl = []; URL.createObjectURL = b => { T.dl.push(b); return 'about:blank'; };"
        + "HTMLAnchorElement.prototype.click = function () { T.dl.push(this.download); };",
        hash="applications",
    )
    assert "1 follow-up due" in got["summary"]
    assert got["chip"] == "overdue" and not got["globexChip"]
    assert got["suggest"] == got["td"]  # Pending since 2025: stale already, so today
    assert got["due"] == ["Acme Corp"]
    assert got["file"] == "follow-up-acme-corp.ics"  # one reminder: named after its company
    ics = got["ics"]
    assert ics.count("BEGIN:VEVENT") == 1 and "DTSTART;VALUE=DATE:20260102\r\n" in ics
    assert "SUMMARY:Follow up: Engineer at Acme Corp\r\n" in ics


def test_ics_text_escapes_folds_and_keeps_uids(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        const now = new Date(Date.UTC(2026, 0, 5, 9, 30, 0));
        const r = {company: "Acme, Inc.", role: "Engineer; Platform", applied: "2025-12-01", status: "Pending",
                   url: "https://example.com/" + "x".repeat(120), follow_up: "2026-01-20"};
        const a = icsText([r, {company: "Globex", role: "Engineer", follow_up: ""}], now);
        const b = icsText([r], new Date(Date.UTC(2026, 0, 6)));
        return {a, uidA: a.match(/UID:[^\\r]+/)[0], uidB: b.match(/UID:[^\\r]+/)[0]};
        """,
    )
    a = got["a"]
    assert a.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n") and a.endswith("END:VCALENDAR\r\n")
    lines = a.split("\r\n")
    assert "\n" not in a.replace("\r\n", "")  # CRLF only
    assert all(len(x.encode()) <= 75 for x in lines)  # folded at 75 octets
    assert any(x.startswith(" ") for x in lines)  # the long URL line was folded
    flat = a.replace("\r\n ", "")
    assert a.count("BEGIN:VEVENT") == 1  # the row without a date is skipped
    assert "SUMMARY:Follow up: Engineer\\; Platform at Acme\\, Inc.\r\n" in flat
    assert "DTSTART;VALUE=DATE:20260120\r\nDTEND;VALUE=DATE:20260121\r\n" in flat
    assert "DTSTAMP:20260105T093000Z\r\n" in flat
    assert "DESCRIPTION:Applied 2025-12-01\\nStatus: Pending\\nhttps://example.com/" in flat
    assert got["uidA"] == got["uidB"]  # the same application, the same event


def test_stages_add_edit_remove_and_move_the_status(run_page, job):
    rejected = "Globex,Staff Engineer,,2025-11-20,2026-01-20,Rejected,https://example.com/globex"
    log = f"{HEADER}\n{ACME}\n{rejected}\n"
    got = run_page(
        {DAY: [job(id="a")]},
        OPEN_APPS
        + """
        const chip = (name, stage) => rowOf(name) && rowOf(name).querySelector(`.stagechip[data-stage="${stage}"]`);
        const addStage = async (name, stage, date, note) => {
          const before = file();
          T.click(rowOf(name).querySelector("button.addstage"));
          await T.wait("tr.stage-form");
          T.$("tr.stage-form select.stage-name").value = stage;
          T.$("tr.stage-form input.stage-date").value = date;
          T.$("tr.stage-form input.stage-note").value = note;
          T.click("tr.stage-form .stage-save");
          const after = await changed(before);
          await T.wait(() => chip(name, stage), 15000);
          return after;
        };
        const one = await addStage("Acme", "technical", "2026-01-12", "pair; take-home");
        const two = await addStage("Acme", "screen", "2026-01-05", "");
        const three = await addStage("Globex", "onsite", "2026-01-10", "");
        T.click(chip("Acme", "screen"));
        await T.wait("tr.stage-form");
        T.$("tr.stage-form input.stage-note").value = "recruiter";
        T.click("tr.stage-form .stage-save");
        const four = await changed(three);
        await T.wait(() => chip("Acme", "technical") && !T.$("tr.stage-form"), 15000);
        T.click(chip("Acme", "technical"));
        await T.wait("tr.stage-form .stage-remove");
        T.click("tr.stage-form .stage-remove");
        const five = await changed(four);
        await T.wait(() => !chip("Acme", "technical"), 15000);
        return {one, two, three, five, chips: T.texts("#apps-table .stagechip")};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    acme = 'Acme Corp,"Engineer, Platform",$150K,2025-12-01'
    assert got["one"] == (
        f'{HEADER},stages\n{acme},2026-01-12,Interviewing,https://example.com/1,"technical:2026-01-12:pair, take-home"\n'
        f"{rejected}\n"
    )
    two = f'{acme},2026-01-12,Interviewing,https://example.com/1,"screen:2026-01-05; technical:2026-01-12:pair, take-home"'
    assert two in got["two"]
    # an earlier stage than the last update: the Rejected status stays
    assert got["three"].endswith(f"{rejected},onsite:2026-01-10\n")
    # removing a stage leaves status and updated as they were
    assert f"{acme},2026-01-12,Interviewing,https://example.com/1,screen:2026-01-05:recruiter\n" in got["five"]
    assert got["five"].count("stages") == 1
    assert got["chips"] == ["Screen · 2026-01-05", "Onsite · 2026-01-10"]


def test_stage_in_copy_mode_queues_the_row_with_its_columns(run_page, job):
    rows = [row("Acme Corp", "Engineer", "2025-12-01", "Pending", "https://example.com/1", n=1)]
    got = run_page(
        {DAY: [job(id="a")]},
        TODAY_JS
        + """
        await T.wait("#apps-table tr.app-row");
        T.click("#apps-table tr.app-row button.addstage");
        await T.wait("tr.stage-form");
        T.click("tr.stage-form .stage-save");
        await T.wait(() => T.text("#logcount") === "1");
        return {request: saveRequest(), td};
        """,
        before=snapshot(rows) + NO_API,
        hash="applications",
    )
    td = got["td"]
    assert "columns company,role,salary,applied,updated,status,url,stages; add stages to the header" in got["request"]
    assert f"Acme Corp,Engineer,,2025-12-01,{td},Interviewing,https://example.com/1,screen:{td}" in got["request"]


def test_a_dot_says_when_your_files_need_you(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        await T.wait('#tab-files .attn');
        const before = T.$('#tab-files').title;
        await connectFolder();
        await T.wait(() => !T.$('#tab-files .attn'));
        T.key("j"); T.key("a");
        await T.wait(() => FAKE.writes > 0);
        await T.wait(() => !T.$('#tab-files .attn'));
        return {before, after: !!T.$('#tab-files .attn')};
        """,
        before=fake_fs({"reference/applications.csv": f"{HEADER}\n{GLOBEX}\n"}),
    )
    assert "Application log: not connected" in got["before"] and got["after"] is False
