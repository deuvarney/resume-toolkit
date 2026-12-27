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
                count: T.text("#logcount"), td};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    td = got["td"]
    # the old bytes stay as they were (CRLF kept); the new row follows with the same line ending
    assert got["text"] == log + f"Acme Corp,Senior Engineer,,{td},,Pending,https://example.com/a\r\n"
    assert got["backup"] == log and len(got["backups"]) == 1
    assert "Added to reference/applications.csv" in got["toast"]
    assert got["count"] == "0"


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
                menu: T.$$("#day option").map(o => o.textContent)};
        """,
        before=fake_fs({"toolkit.toml": "", "reference/applications.csv": log}),
    )
    td = got["td"]
    assert got["text"] == (
        f'{HEADER}\nAcme Corp,"Engineer, Platform",$150K,2025-12-01,{td},Rejected,https://example.com/1\n{GLOBEX}\n'
    )
    assert got["source"].startswith("Live from reference/applications.csv")
    assert "📋 Applications (2)" in got["menu"]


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
