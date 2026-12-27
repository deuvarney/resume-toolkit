"""The page data file (#66) and "questions ready" chips (#67), in headless Chrome with
made-up jobs and a fake File System Access API (no real files are touched)."""

import json

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"
PATH = "jobs/marks.json"

# A fake home folder: FAKE.files maps "jobs/marks.json" -> text; FAKE.writes counts writes.
FAKE_FS = r"""
window.FAKE = {files: %s, writes: 0, written: []};
function fakeFile(path) {
  return {kind: "file", name: path.split("/").at(-1),
    queryPermission: async () => "granted", requestPermission: async () => "granted",
    getFile: async () => ({text: async () => {
      if (!(path in FAKE.files)) throw new DOMException("gone", "NotFoundError");
      return FAKE.files[path]; }}),
    createWritable: async () => { let buf = "";
      return {write: async t => { buf += t; }, close: async () => { FAKE.files[path] = buf; FAKE.writes++; FAKE.written.push(path); }}; }};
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
window.showSaveFilePicker = async () => fakeFile("elsewhere/my-marks.json");  // a new file, not there yet
"""


def fake_fs(files, local=None, base=None):
    js = FAKE_FS % json.dumps({"toolkit.toml": "", "jobs/index.html": "", **files})
    for key, value in (local or {}).items():
        js += f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(value))});\n"
    if base is not None:
        js += f"localStorage.setItem('jobwatch.pagedata.base', {json.dumps(json.dumps(base))});\n"
    return js


def doc(**kinds):
    return json.dumps({"kind": "jobwatch-export", "version": 2, "exported": "2026-01-04", **kinds})


def mark(m, at="2026-01-04", **kw):
    return {
        "mark": m,
        "day": DAY,
        "title": kw.get("title", "Engineer"),
        "company": kw.get("company", "Acme Corp"),
        "at": at,
    }


CONNECT = """
await connectFolder();
await T.wait(() => PD.runs > 0 && !PD.busy);
"""


def test_folder_connected_saves_changes_to_marks_json_with_a_backup(run_page, job):
    got = run_page(
        {DAY: [job(id="a"), job(id="b", title="Other")]},
        CONNECT
        + """
        const empty = {state: PD.state.s, exists: "jobs/marks.json" in FAKE.files && FAKE.files["jobs/marks.json"] !== ""};
        doMark(JOBS.get("a"), "interested");
        await T.wait(() => FAKE.written.includes("jobs/marks.json"));
        const first = JSON.parse(FAKE.files["jobs/marks.json"]);
        doMark(JOBS.get("b"), "skip");
        await T.wait(() => FAKE.written.filter(p => p === "jobs/marks.json").length >= 2);
        const second = JSON.parse(FAKE.files["jobs/marks.json"]);
        openFiles();
        return {empty, first: Object.keys(first["jobwatch.marks"]), second: Object.keys(second["jobwatch.marks"]).sort(),
                kind: second.kind, backup: Object.keys(FAKE.files).filter(k => k.startsWith("jobs/marks.json.bak-")).length,
                kept: (BACKUPS.pagedata || []).length, status: T.text("#pdsec .pdstatus")};
        """,
        before=fake_fs({}),
    )
    assert got["empty"] == {"state": "ready", "exists": False}  # nothing stored yet: no file created
    assert got["first"] == ["a"] and got["second"] == ["a", "b"]
    assert got["kind"] == "jobwatch-export"  # the Export format: Import reads it too
    assert got["backup"] == 1 and got["kept"] == 1  # the first version, before the second write
    assert got["status"].startswith("Saved to jobs/marks.json")


def test_opening_merges_the_file_and_this_browser(run_page, job):
    file_doc = doc(
        **{
            "jobwatch.marks": {"a": mark("interested")},
            "jobwatch.notes": {"b": {"text": "referral", "at": "2026-01-03"}},
        }
    )
    got = run_page(
        {DAY: [job(id="a"), job(id="b", title="Other"), job(id="c", title="Third")]},
        CONNECT
        + """
        await T.wait(() => FAKE.writes > 0);
        const f = JSON.parse(FAKE.files["jobs/marks.json"]);
        return {marks: Object.keys(f["jobwatch.marks"]).sort(), notes: Object.keys(f["jobwatch.notes"]),
                local: Object.keys(T.ls("jobwatch.marks")).sort(), noteShown: !!T.$('#main .card.job[data-id="b"] .usernote'),
                interested: T.$$("#main .card.job.mark-interested").map(el => el.dataset.id)};
        """,
        before=fake_fs({PATH: file_doc}, local={"jobwatch.marks": {"c": mark("skip")}}),
    )
    assert got["marks"] == ["a", "c"] and got["local"] == ["a", "c"]  # union: nothing lost on either side
    assert got["notes"] == ["b"] and got["noteShown"]
    assert got["interested"] == ["a"]


def test_three_way_merge_keeps_removals_and_takes_the_files_changes(run_page, job):
    base = {
        "jobwatch.marks": {"a": mark("interested"), "b": mark("skip")},
        "jobwatch.notes": {},
        "jobwatch.snooze": {},
        "jobwatch.views": {},
        "jobwatch.alerts": {"settings": {"on": False, "min": 70}},
    }
    file_doc = doc(**{"jobwatch.marks": {"a": mark("interested"), "b": mark("applied", at="2026-01-05")}})
    got = run_page(
        {DAY: [job(id="a"), job(id="b", title="Other")]},
        CONNECT
        + """
        await T.wait(() => FAKE.writes > 0);
        return {file: JSON.parse(FAKE.files["jobs/marks.json"])["jobwatch.marks"], local: T.ls("jobwatch.marks")};
        """,
        # this browser removed a's mark since the last sync; the file changed b (another browser)
        before=fake_fs({PATH: file_doc}, local={"jobwatch.marks": {"b": mark("skip")}}, base=base),
    )
    assert list(got["file"]) == ["b"] and got["file"]["b"]["mark"] == "applied"  # a's removal sticks
    assert got["local"] == got["file"]


def test_a_real_disagreement_asks_and_decide_later_writes_nothing(run_page, job):
    file_doc = doc(**{"jobwatch.notes": {"a": {"text": "from the file", "at": "2026-01-04"}}})
    got = run_page(
        {DAY: [job(id="a")]},
        """
        connectFolder();
        await T.wait("#pddlg[open]");
        const rows = T.$$("#pddlg tbody tr").length, text = T.text("#pddlg");
        T.click("#pdlater");
        await T.wait(() => PD.state.s === "conflict");
        const later = {writes: FAKE.writes, note: T.ls("jobwatch.notes").a.text};
        openFiles();
        const status = T.text("#pdsec .pdstatus");
        T.click(T.$$("#pdsec button").find(b => b.textContent === "Decide now"));
        await T.wait("#pddlg[open]");
        T.click("#pdallfile");
        await T.wait(() => FAKE.writes > 0 || PD.state.s === "ok");
        return {rows, text, later, status, note: T.ls("jobwatch.notes").a.text, state: PD.state.s};
        """,
        before=fake_fs(
            {PATH: file_doc}, local={"jobwatch.notes": {"a": {"text": "from this browser", "at": "2026-01-04"}}}
        ),
    )
    assert got["rows"] == 1 and "from the file" in got["text"] and "from this browser" in got["text"]
    assert got["later"] == {"writes": 0, "note": "from this browser"}
    assert got["status"].startswith("Not saved: 1 entry to decide")
    assert got["note"] == "from the file" and got["state"] == "ok"


def test_newer_change_wins_without_asking(run_page, job):
    file_doc = doc(**{"jobwatch.notes": {"a": {"text": "newer, from the file", "at": "2026-01-05"}}})
    got = run_page(
        {DAY: [job(id="a")]},
        CONNECT + "return {state: PD.state.s, asked: !!T.$('#pddlg[open]'), note: T.ls('jobwatch.notes').a.text};",
        before=fake_fs({PATH: file_doc}, local={"jobwatch.notes": {"a": {"text": "older", "at": "2026-01-02"}}}),
    )
    assert got == {"state": "ok", "asked": False, "note": "newer, from the file"}


def test_not_a_page_data_file_is_left_alone(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        CONNECT + "return {state: PD.state.s, msg: PD.state.msg, text: FAKE.files['jobs/marks.json']};",
        before=fake_fs({PATH: '{"something": "else"}'}, local={"jobwatch.marks": {"a": mark("skip")}}),
    )
    assert got["state"] == "error" and "isn't a page data file" in got["msg"]
    assert got["text"] == '{"something": "else"}'


def test_nothing_connected_changes_nothing_and_a_chosen_file_works(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        doMark(JOBS.get("a"), "interested");
        await T.sleep(2000);
        openFiles();
        const before = {writes: FAKE.writes, status: T.text("#pdsec .pdstatus") ||
          T.text('#filesbody tr[data-kind="pagedata"] .fstatus, #filesbody tr[data-kind="pagedata"] td:nth-child(2)')};
        await pdConnectFile();
        await T.wait(() => FAKE.written.includes("elsewhere/my-marks.json"));
        renderFiles();  // the Files page (it replaced the dialog)
        return {before, marks: Object.keys(JSON.parse(FAKE.files["elsewhere/my-marks.json"])["jobwatch.marks"]),
                status: T.text("#pdsec .pdstatus")};
        """,
        before=fake_fs({}),
    )
    # not connected: no page-data options box; the Files table's row says where the data is
    assert got["before"]["writes"] == 0
    assert (
        got["before"]["status"].startswith("Not connected") and "kept in this browser only" in got["before"]["status"]
    )
    assert got["marks"] == ["a"] and got["status"].startswith("Saved to my-marks.json")


# ---------------------------------------------------------------- questions ready (#67)
def test_questions_ready_chips_from_the_card_and_from_data_forms(run_page, job):
    forms = [
        {
            "dir": "applications/acme_45524090",
            "url": "https://boards.example.com/acme/jobs/4552409009",
            "platform": "greenhouse",
            "board": "acme",
            "id": "4552409009",
            "title": "Engineer",
            "questions": "applications/acme_45524090/questions.md",
            "answers": "",
            "count": 12,
        },
    ]
    got = run_page(
        {
            DAY: [
                job(
                    id="a",
                    forms={
                        "dir": "applications/x",
                        "questions": "applications/x/questions.md",
                        "answers": "applications/x/answers.md",
                        "count": 3,
                    },
                ),
                job(id="b", title="Other", apply_url="https://job-boards.example.com/acme/jobs/4552409009?gh_src=1"),
                job(id="c", title="Third"),
            ]
        },
        """
        const chips = id => T.$$(`#main .card.job[data-id="${id}"] .chip.qready`).map(a => [a.textContent, a.getAttribute("href")]);
        return {a: chips("a"), b: chips("b"), c: chips("c")};
        """,
        before=f"window.JOBWATCH = window.JOBWATCH || {{}}; JOBWATCH.forms = {json.dumps(forms)};",
    )
    assert got["a"] == [
        ["📝 Questions ready", "applications/x/questions.md"],
        ["✎ Answers drafted", "applications/x/answers.md"],
    ]
    assert got["b"] == [["📝 Questions ready", "applications/acme_45524090/questions.md"]]  # matched by the job ID
    assert got["c"] == []
