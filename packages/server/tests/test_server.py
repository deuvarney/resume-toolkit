"""toolkit-server: who it answers, which files it touches, which commands it runs, and the real pages against a
real server in headless Chrome. The home folder is a copy of the sample user; no request leaves this machine."""

import http.client
import importlib.util
import json
import shutil
import threading
import time
from pathlib import Path

import pytest

from rtk_core.paths import Paths
from rtk_documents.cli import render_main
from rtk_server import commands, coverage, documents
from rtk_server.app import Server
from rtk_server.commands import BadRequest, argv_for
from rtk_server.files import Files, NotAllowed

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("page_harness", ROOT / "packages" / "outputs" / "tests" / "conftest.py")
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)

LOG = "reference/applications.csv"


@pytest.fixture
def paths(tmp_path):
    home = tmp_path / "home"
    shutil.copytree(ROOT / "examples" / "user", home)
    shutil.rmtree(home / "jobs", ignore_errors=True)
    return Paths(home=home, repo=ROOT)


@pytest.fixture
def server(paths):
    srv = Server(paths, 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(server, method, path, body=None, key=True, **headers):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    send = {"X-RTK-Key": server.key} if key else {}
    if method in ("PUT", "POST"):
        send["X-RTK"] = "1"
    send.update({k.replace("_", "-"): v for k, v in headers.items()})
    conn.request(method, path, body=body, headers={k: v for k, v in send.items() if v is not None})
    res = conn.getresponse()
    out = res.status, dict(res.getheaders()), res.read()
    conn.close()
    return out


def test_only_the_key_from_the_printed_address_gets_in(server):
    assert call(server, "GET", "/index.html", key=False)[0] == 403
    assert call(server, "GET", "/data/applications.js", key=False)[0] == 403
    assert call(server, "GET", "/?key=wrong", key=False)[0] == 403
    status, headers, _ = call(server, "GET", f"/?key={server.key}", key=False)
    cookie = headers["Set-Cookie"]
    assert status == 303 and headers["Location"] == "/index.html"
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    status, headers, body = call(server, "GET", "/index.html", key=False, Cookie=cookie.split(";")[0])
    assert status == 200 and headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert b"server.js" in body and server.key.encode() not in body  # the key is never written into a page


@pytest.mark.parametrize(
    "headers",
    [
        {"Host": "evil.example"},
        {"Origin": "http://evil.example"},
        {"Sec_Fetch_Site": "cross-site", "Sec_Fetch_Dest": "script"},  # <script src> from another site
        {"Sec_Fetch_Site": "same-site", "Sec_Fetch_Dest": "empty"},  # another port on this machine
    ],
)
def test_other_sites_are_refused_even_with_the_cookie(server, headers):
    assert call(server, "GET", "/data/applications.js", **headers)[0] == 403


def test_a_link_from_elsewhere_opens_a_page_but_reads_no_data(server):
    nav = {"Sec_Fetch_Site": "cross-site", "Sec_Fetch_Dest": "document"}
    assert call(server, "GET", "/index.html", **nav)[0] == 200
    assert call(server, "GET", "/data/applications.js", **nav)[0] == 403


def test_a_rendered_document_is_served_sandboxed(server, paths):
    (paths.base / "page.html").write_text("<p>hello</p>")
    status, headers, _ = call(server, "GET", "/base/page.html")
    policy = headers["Content-Security-Policy"]
    assert status == 200 and policy.startswith("sandbox") and "allow-same-origin" not in policy


def test_a_change_needs_the_header_another_site_cannot_add(server, paths):
    before = (paths.home / LOG).read_bytes()
    assert call(server, "PUT", f"/api/file?path={LOG}", b"x", X_RTK=None)[0] == 403
    assert call(server, "POST", "/api/command", json.dumps({"name": "version"}), X_RTK=None)[0] == 403
    assert (paths.home / LOG).read_bytes() == before


def test_the_pages_files_can_be_read_written_and_backed_up(server, paths):
    status, headers, body = call(server, "GET", f"/api/file?path={LOG}")
    assert status == 200 and body == (paths.home / LOG).read_bytes() and int(headers["X-Modified"]) > 0
    text = "company,role,salary,applied,updated,status,url\r\nAcme,Engineer,,2026-01-05,,Pending,\r\n"
    assert call(server, "PUT", f"/api/file?path={LOG}", text.encode())[0] == 200
    assert (paths.home / LOG).read_bytes() == text.encode()  # line endings kept
    assert call(server, "PUT", f"/api/file?path={LOG}.bak-20260105", b"old")[0] == 200
    listed = json.loads(call(server, "GET", "/api/list?dir=reference")[2])
    assert "applications.csv" in listed and "applications.csv.bak-20260105" in listed
    assert "applicant-profile.toml" in listed  # the results page edits home states and commute places
    assert "confirmed-skills.md" not in listed
    assert call(server, "GET", "/api/file?path=jobs/marks.json")[0] == 404  # not made yet
    assert call(server, "PUT", "/api/file?path=jobs/marks.json", b"{}")[0] == 200


@pytest.mark.parametrize(
    "name",
    [
        "reference/confirmed-skills.md",
        "base/Resume_Base.txt",
        "../secrets.txt",
        "/etc/passwd",
        "reference/applications.csv.bak-x",
        "reference/../toolkit.toml",
    ],
)
def test_no_other_file_is_reachable_through_the_file_api(server, paths, name):
    assert call(server, "GET", f"/api/file?path={name}")[0] == 403
    assert call(server, "PUT", f"/api/file?path={name}", b"x")[0] == 403


@pytest.mark.parametrize("path", ["/data/../../toolkit.toml", "/data/%2e%2e/%2e%2e/toolkit.toml", "/tailored/../toolkit.toml",
                                  "/base/%2e%2e/toolkit.toml", "/logs/jobwatch.log", "/toolkit.toml"])  # fmt: skip
def test_served_folders_cannot_be_left(server, path):
    assert call(server, "GET", path)[0] == 404


def test_a_configured_log_outside_the_usual_place_is_the_one_served(paths, tmp_path):
    config = paths.config.read_text()
    elsewhere = tmp_path / "elsewhere.csv"
    paths.config.write_text(config.replace('table = "reference/applications.csv"', f'table = "{elsewhere}"'))
    files = Files(paths)
    assert files.kinds()["applications"] == elsewhere.as_posix()
    files.write(elsewhere.as_posix(), b"x")
    with pytest.raises(NotAllowed):
        files.write(LOG, b"x")


def test_data_files_are_built_from_the_files_as_they_are_now(server, paths):
    (paths.home / LOG).write_text(
        "company,role,salary,applied,updated,status,url\nInitech,Engineer,,2026-01-05,,Pending,\n"
    )
    assert b"Initech" in call(server, "GET", "/data/applications.js")[2]
    assert b'"profiles"' in call(server, "GET", "/data/settings.js")[2]
    assert b"JOBWATCH.days = []" in call(server, "GET", "/data/index.js")[2]  # no run yet


def test_commands_are_a_fixed_list_with_checked_values(paths):
    assert argv_for(paths, {"name": "run", "profile": "default", "days": 3, "max_jobs": 5, "dry_run": True}) == [
        "jobwatch", "--no-open", "--profile=default", "--days=3", "--max-jobs=5", "--dry-run"]  # fmt: skip
    assert argv_for(paths, {"name": "rebuild", "day": "2026-01-05"}) == [
        "jobwatch",
        "--no-open",
        "--rebuild=2026-01-05",
    ]
    for bad in (
        {"name": "rm"},
        {"name": "run", "days": 2},
        {"name": "run", "max_jobs": "5"},
        {"name": "run", "profile": "a b; rm"},
        {"name": "rebuild", "day": "2026-13-01"},
        {"name": "lint", "path": "../x.txt"},
        {"name": "render", "path": "toolkit.toml"},
        {"name": "fetch", "url": "file:///etc/passwd"},
        {"name": "fetch", "url": "--max-requests=900"},
    ):
        with pytest.raises(BadRequest):
            argv_for(paths, bad)


def test_an_existing_pdf_is_only_replaced_when_asked(paths):
    resume = "base/Resume_Base.txt"
    assert argv_for(paths, {"name": "render", "path": resume})[0] == "resume-render"
    (paths.home / resume).with_suffix(".pdf").write_bytes(b"%PDF sent")
    with pytest.raises(BadRequest, match="already exists"):
        argv_for(paths, {"name": "render", "path": resume})
    assert argv_for(paths, {"name": "render", "path": resume, "overwrite": True})[0] == "resume-render"


@pytest.mark.slow
def test_a_command_runs_once_at_a_time_and_reports_its_output(server):
    status, _, body = call(server, "POST", "/api/command", json.dumps({"name": "lint", "path": "base/Resume_Base.txt"}))
    assert status == 200 and json.loads(body)["running"]
    assert call(server, "POST", "/api/command", json.dumps({"name": "version"}))[0] == 409
    server.runner.wait(60)
    done = json.loads(call(server, "GET", "/api/command")[2])
    assert done["running"] is False and done["code"] == 0 and done["output"], done
    assert call(server, "POST", "/api/command", json.dumps({"name": "version"}))[0] == 200
    server.runner.wait(60)
    assert "0.0." in "\n".join(server.runner.status()["output"])


def test_stop_interrupts_the_command_as_ctrl_c_would(paths, monkeypatch):
    monkeypatch.setattr(commands, "LAUNCH", commands.SETUP + "import time; print('up', flush=True); time.sleep(60)")
    runner = commands.Runner(paths)
    runner.start({"name": "version"})
    for _ in range(200):
        if runner.lines:
            break
        time.sleep(0.05)
    runner.stop()
    runner.wait(20)
    status = runner.status()
    assert status["running"] is False and status["code"] in (130, -2, 1)
    assert "KeyboardInterrupt" in "\n".join(status["output"])


def in_chrome(server, tmp_path, monkeypatch, page, script, ready, axe=False):
    """Open a page of the running server in headless Chrome and run `script` in it."""
    if not harness.CHROME:
        pytest.skip("Chrome not installed")
    test_js = (
        harness.HARNESS
        + "\naddEventListener('load', async () => {\n  let out;\n  try {\n"
        + f"    await T.wait({json.dumps(ready)}, 15000);\n    out = {{ok: true, value: await (async () => {{\n{script}\n    }})()}};\n"
        + "  } catch (e) { out = {ok: false, error: String(e && e.stack || e)}; }\n"
        + "  const pre = document.createElement('pre'); pre.id = '__result'; pre.textContent = JSON.stringify(out); document.body.append(pre);\n});\n"
    )
    real = server.page
    if axe:
        test_js = harness.AXE.read_text().replace("</script", "<\\/script") + "\n" + test_js
    tag = b"<head>\n<script>" + test_js.encode() + b"</script>"
    monkeypatch.setattr(server, "page", lambda name: real(name).replace(b"<head>", tag, 1))
    url = server.url if page == "index.html" else server.url.replace("/?", f"/{page}?")
    return harness.result_of(harness.chrome_dom(url, tmp_path / "profile", timeout=90))


@pytest.mark.slow
def test_the_results_page_is_connected_and_writes_the_log_with_a_backup(server, paths, tmp_path, monkeypatch):
    before = (paths.home / LOG).read_text()
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "index.html",
        """
        await T.wait(() => typeof isConnected === 'function' && isConnected('applications') && document.querySelector('a[href="toolkit.html"]'), 15000);
        await changeFile('applications', appendRows('applications', ['Initech,Engineer,,2026-01-05,,Pending,']));
        await T.wait(() => PD.state.s === 'ready' || PD.state.s === 'ok', 8000);
        return {home: CONN.home.name, state: STATE.applications.s, path: postingPath({posting: 'postings/a.md'}),
                filesTab: T.$('#tab-files').offsetParent !== null, toSave: T.$('#openlog').offsetParent !== null};
        """,
        "#main p, #main .card, #main .empty",
    )
    after = (paths.home / LOG).read_text()
    assert got["filesTab"] is False and got["toSave"] is False
    assert got["home"] == "home" and got["state"] == "ok" and got["path"] == f"{paths.home}/jobs/postings/a.md"
    assert after.startswith(before) and after.rstrip().endswith("Initech,Engineer,,2026-01-05,,Pending,")
    backups = list((paths.home / "reference").glob("applications.csv.bak-*"))
    assert [b.read_text() for b in backups] == [before]


@pytest.mark.slow
def test_the_profiles_page_reads_the_config_through_the_server(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "preferences.html",
        """
        await T.wait(() => T.$('#conn') && T.$('#conn').dataset.state === 'ok', 15000);
        return T.text('#conn');
        """,
        "#conn",
    )
    assert "connected" in got


@pytest.mark.slow
def test_the_toolkit_page_shows_a_command_and_starts_the_next(server, tmp_path, monkeypatch):
    # Chrome's test clock can't wait for a real process: the first command finishes before the page opens
    server.runner.start({"name": "plugins"})
    server.runner.wait(60)
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "toolkit.html",
        """
        await T.wait(() => T.$$('#docs .doc').length && /plugins finished/.test(T.text('#status')), 15000);
        const out = {docs: T.texts('#docs h3'), out: T.text('#output'), tab: T.text('nav.tabs [aria-current=page]'),
                     stop: T.$('#stop').offsetParent !== null, axe: await T.axe(document)};
        out.about = T.$$('.tasks .info').length;
        const high = () => T.$('#output').getBoundingClientRect().height;
        const was = high();
        T.$('#grip').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp'}));
        out.taller = high() > was;
        T.click('#grow');
        out.grown = [T.text('#grow'), high() > was + 40];
        T.click('[data-command="version"]');
        await T.wait(() => /version/.test(T.text('#status')), 8000);
        return out;
        """,
        "#docs",
        axe=True,
    )
    assert got["stop"] is False and got["axe"] == []
    assert got["about"] == 10 and got["taller"] and got["grown"] == ["Shrink", True]
    assert "Base documents" in got["docs"] and "viewer" in got["out"] and got["tab"] == "Toolkit"
    server.runner.wait(60)
    assert server.runner.status()["name"] == "version" and server.runner.status()["code"] == 0


@pytest.mark.slow
def test_a_long_document_list_scrolls_and_jumps_by_letter(server, tmp_path, monkeypatch):
    for company in ("Zeta", "Acme", "Mango", "Beta", "Delta", "Kilo", "9lives", "Omega"):
        folder = server.paths.home / "tailored" / company
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"Resume_{company}.txt").write_text("Jane Doe\n")
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "toolkit.html",
        """
        await T.wait(() => T.$$('#docs .company').length >= 8, 15000);
        const box = T.$('#docs');
        const out = {names: T.texts('#docs h3'), letters: T.texts('#az button'), scrolls: box.scrollHeight > box.clientHeight,
                     axe: await T.axe(document)};
        T.$$('#az button').find(b => b.textContent === 'M').click();
        out.moved = box.scrollTop > 0;
        out.current = T.text('#az [aria-current=true]');
        return out;
        """,
        "#docs",
        axe=True,
    )
    assert got["names"][0].startswith("Base documents") and got["names"][1:3] == ["9lives", "Acme"]
    assert got["letters"] == ["#", "A", "B", "D", "K", "M", "O", "Z"]
    assert got["scrolls"] and got["moved"] and got["current"] == "M" and got["axe"] == []


DOC = "base/Resume_Base.txt"


def test_the_editor_previews_and_saves_without_touching_a_sent_document(server, paths):
    status, _, body = call(server, "GET", f"/api/document?path={DOC}")
    text = json.loads(body)["text"]
    assert status == 200 and text == (paths.home / DOC).read_text()
    status, _, body = call(server, "POST", "/api/preview", json.dumps({"path": DOC, "text": text}))
    got = json.loads(body)
    assert status == 200 and got["kind"] == "resume" and got["lengths"] and "<html" in got["html"].lower()
    sent = "tailored/Initech/Resume_Initech.txt"
    (paths.home / sent).parent.mkdir(parents=True)
    (paths.home / sent).write_text(text)
    (paths.home / sent).with_suffix(".pdf").write_bytes(b"sent")
    (paths.home / LOG).write_text(
        "company,role,salary,applied,updated,status,url\nInitech Inc,Engineer,,2026-01-05,,Pending,\n"
    )
    assert call(server, "PUT", f"/api/document?path={sent}", (text + "x").encode())[0] == 409
    assert call(server, "POST", "/api/command", json.dumps({"name": "render", "path": sent}))[0] == 409
    listed = json.loads(call(server, "GET", "/api/documents")[2])
    mine = next(d for d in listed if d["path"] == sent)
    assert (mine["company"], mine["type"], mine["variant"], mine["sent"]) == ("Initech Inc", "Resume", "", True)
    changed = (text + "\n").encode()
    assert call(server, "PUT", f"/api/document?path={DOC}", changed)[0] == 200
    assert (paths.home / DOC).read_bytes() == changed
    assert [b.read_text() for b in (paths.home / "base").glob("*.bak-*")] == [text]
    assert call(server, "PUT", "/api/document?path=tailored/Acme/New.txt&new=1", changed)[0] == 200
    for bad in (f"{DOC}&new=1", "toolkit.toml&new=1", "../outside.txt&new=1", "toolkit.toml"):
        assert call(server, "PUT", f"/api/document?path={bad}", "x")[0] == 400, bad


def test_a_document_marked_as_sent_is_locked(server, paths, monkeypatch):
    sent = "tailored/Initech/Resume_Initech.txt"
    (paths.home / sent).parent.mkdir(parents=True)
    text = (paths.home / DOC).read_text()
    (paths.home / sent).write_text(text)
    assert call(server, "POST", f"/api/sent?path={sent}&mark=1")[0] == 400  # nothing rendered yet
    pdf = (paths.home / sent).with_suffix(".pdf")
    pdf.write_bytes(b"what I sent")
    assert call(server, "POST", f"/api/sent?path={sent}&mark=1", X_RTK=None)[0] == 403
    status, _, body = call(server, "POST", f"/api/sent?path={sent}&mark=1")
    day = json.loads(body)["marked"]
    assert status == 200 and day
    assert json.loads(call(server, "GET", f"/api/document?path={sent}")[2])["marked"] == day
    # no override: not saving, not rendering, not with "sent=ok" or "overwrite"
    assert call(server, "PUT", f"/api/document?path={sent}&sent=ok", (text + "x").encode())[0] == 400
    render = {"name": "render", "path": sent, "overwrite": True}
    assert call(server, "POST", "/api/command", json.dumps(render))[0] == 400
    (paths.home / sent).with_suffix(".docx").write_bytes(b"word I sent")
    assert call(server, "POST", "/api/command", json.dumps({**render, "word": True}))[0] == 400
    assert (
        call(server, "PUT", "/api/document?path=tailored/Initech/Resume_Initech_2.txt&new=1", text.encode())[0] == 200
    )
    monkeypatch.setenv("RESUME_TOOLKIT_HOME", str(paths.home))
    with pytest.raises(SystemExit, match="marked as sent"):
        render_main([str(paths.home / sent), "--renderers=html,docx"])
    assert pdf.read_bytes() == b"what I sent" and (paths.home / sent).read_text() == text
    assert json.loads(call(server, "POST", f"/api/sent?path={sent}&mark=0")[2]) == {"marked": ""}
    assert call(server, "PUT", f"/api/document?path={sent}", (text + "x").encode())[0] == 200
    (paths.home / "reference" / "sent.json").write_text("not json")
    assert call(server, "PUT", f"/api/document?path={sent}", (text + "y").encode())[0] == 400  # stays locked


def test_the_word_copy_is_made_by_the_docx_renderer(server, paths):
    argv = argv_for(paths, {"name": "render", "path": DOC, "word": True})
    assert argv[2:] == ["--renderers=docx", "--no-lint"]
    assert call(server, "POST", "/api/command", json.dumps({"name": "render", "path": DOC, "word": True}))[0] == 200
    server.runner.wait(60)
    assert server.runner.status()["code"] == 0, server.runner.status()["output"]
    docx = (paths.home / DOC).with_suffix(".docx")
    status, _, body = call(server, "GET", "/" + DOC.replace(".txt", ".docx"))
    assert status == 200 and body == docx.read_bytes() and body[:2] == b"PK"
    assert not (paths.home / DOC).with_suffix(".pdf").exists()


def test_posting_coverage_reports_and_changes_nothing(server, paths):
    sent = "tailored/Initech/Resume_Initech.txt"
    (paths.home / sent).parent.mkdir(parents=True)
    text = "SKILLS\n➢ Backend: Node.js | Postgres | Widgetry\n"
    (paths.home / sent).write_text(text)

    def ask(doc):
        return json.loads(call(server, "POST", "/api/coverage", json.dumps({"path": doc, "text": text}))[2])

    assert "No saved postings yet" in ask(sent)["note"]
    assert ask(DOC)["postings"] == []
    folder = paths.jobs / "postings"
    folder.mkdir(parents=True)
    (folder / "a.md").write_text("# Engineer — Initech, Inc.\n\nNode, PostgreSQL, Kubernetes, widgetry and the rest.\n")
    (folder / "b.md").write_text("# Engineer — Globex\n\nRust\n")
    got = ask(sent)
    assert [p["id"] for p in got["postings"]] == ["a.md"]
    assert got["mentioned"] == ["Node.js", "PostgreSQL", "Widgetry"] and got["missing"] == ["Kubernetes"]
    assert (paths.home / sent).read_text() == text
    # a base document has no company: every saved posting is offered, and none is compared until one is picked
    got = ask(DOC)
    assert sorted(p["id"] for p in got["postings"]) == ["a.md", "b.md"] and got["posting"] == "" and not got["matched"]
    assert "Choose another" not in got["note"] and "Choose a saved job" in got["note"]
    body = {"path": DOC, "text": text, "posting": "b.md"}
    got = json.loads(call(server, "POST", "/api/coverage", json.dumps(body))[2])
    assert got["posting"] == "b.md" and got["missing"] == ["Rust"]
    body["posting"] = "../../toolkit.toml"
    assert json.loads(call(server, "POST", "/api/coverage", json.dumps(body))[2])["posting"] == ""


@pytest.mark.slow
def test_the_editor_compares_shows_coverage_and_locks(server, tmp_path, monkeypatch):
    home = server.paths.home
    sent = "tailored/Initech/Resume_Initech.txt"
    (home / sent).parent.mkdir(parents=True)
    (home / sent).write_text((home / DOC).read_text() + "\n➢ An added line about Kubernetes.\n")
    (home / sent).with_suffix(".pdf").write_bytes(b"sent")
    (server.paths.jobs / "postings").mkdir(parents=True)
    (server.paths.jobs / "postings" / "a.md").write_text("# Engineer — Initech\n\nKubernetes and Rust.\n")
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "editor.html",
        """
        await T.wait(() => T.$$('#lengths tr').length && T.$('#text').value, 15000);
        T.$('#doc').value = 'tailored/Initech/Resume_Initech.txt';
        T.$('#doc').dispatchEvent(new Event('change'));
        await T.wait(() => T.$('#text').value.includes('added line') && !T.$('#mark').disabled, 8000);
        T.click('#t-compare');
        await T.wait(() => T.$$('#diff li.add').length, 8000);
        const out = {added: T.text('#diff li.add'), compare: await T.axe(document)};
        T.click('#t-posting');
        await T.wait(() => !T.$('#cover').hidden, 8000);
        out.named = T.texts('#named li'); out.unnamed = T.texts('#unnamed li');
        out.posting = await T.axe(document);
        T.click('#mark');
        await T.wait(() => !T.$('#locked').hidden, 8000);
        out.locked = [T.$('#text').readOnly, T.$('#save').disabled, T.$('#render').disabled, T.text('#mark')];
        out.axe = await T.axe(document);
        T.click('#mark');
        await T.wait('dialog[open] .btn.danger', 8000);
        T.click('dialog[open] .btn.danger');
        await T.wait(() => T.$('#locked').hidden, 8000);
        out.unlocked = !T.$('#text').readOnly;
        return out;
        """,
        "#lengths",
        axe=True,
    )
    assert got["added"].endswith("An added line about Kubernetes.")
    assert got["named"] == ["Kubernetes"] and got["unnamed"] == ["Rust"]
    assert got["compare"] == got["posting"] == got["axe"] == []
    assert got["locked"] == [True, True, True, "Unmark as sent"] and got["unlocked"]


def test_the_new_commands_take_checked_values_and_problems_are_listed(server, paths):
    argv = argv_for(paths, {"name": "run", "sources": "boards, other", "max_pages": 3, "dry_run": True})
    assert "--sources=boards,other" in argv and "--max-pages=3" in argv
    assert argv_for(paths, {"name": "tidy"}) == ["applications", "--write"]
    for bad in ({"name": "run", "sources": "a b"}, {"name": "init"}):
        with pytest.raises(BadRequest):
            argv_for(paths, bad)
    (paths.jobs / "logs").mkdir(parents=True)
    (paths.jobs / "logs" / "errors.log").write_text("boom\n")
    (paths.jobs / "retry.json").write_text(json.dumps({"jobs": {"j1": {"source": "boards", "attempts": 2}}}))
    got = json.loads(call(server, "GET", "/api/problems")[2])
    assert got["errors"] == ["boom"]
    assert got["retry"] == [{"source": "boards", "error": "", "attempts": "2"}]
    (paths.jobs / "retry.json").write_text(json.dumps({"jobs": {}}))  # what a clean run leaves behind
    assert json.loads(call(server, "GET", "/api/problems")[2])["retry"] == []
    info = json.loads(call(server, "GET", "/api/info")[2])
    assert info["profile_sources"]["default"] == ["boards"] and "remotive" in info["sources"]


@pytest.mark.slow
def test_the_editor_page_shows_lengths_and_saves(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "editor.html",
        """
        await T.wait(() => T.$$('#lengths tr').length && T.$('#text').value, 15000);
        const out = {axe: await T.axe(document), tab: T.text('nav.tabs [aria-current=page]')};
        T.$('#text').value += 'x';
        T.$('#text').dispatchEvent(new Event('input'));
        T.click('#save');
        await T.wait(() => T.text('#status') === 'Saved.', 8000);
        return out;
        """,
        "#lengths",
        axe=True,
    )
    assert got == {"axe": [], "tab": "Documents"}


@pytest.mark.slow
def test_prepare_and_run_open_on_the_results_page(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "index.html",
        """
        await T.wait('#rtk-runbtn', 15000);
        T.click('#rtk-runbtn');
        await T.wait(() => T.$$('#rtk-profile option').length, 8000);
        const out = {run: await T.axe(T.$('#rtk-run'))};
        T.$('#rtk-run').close();
        window.RTK_SERVER.prepare({title: 'Engineer', company: 'Acme', url: 'https://example.com/1', posting: '', request: 'x'});
        out.fit = T.text('#rtk-prepare-fit-p');
        T.click('#rtk-prepare-form');
        out.prepare = T.text('#rtk-prepare');
        out.axe = await T.axe(T.$('#rtk-prepare'));
        return out;
        """,
        "#rtk-runbtn",
        axe=True,
    )
    assert (
        got["run"] == []
        and got["axe"] == []
        and "Find the application form" in got["prepare"]
        and "Your stack" in got["fit"]
    )


def test_rules_can_be_chosen_changed_and_saved_from_the_editor(server, paths):
    got = json.loads(call(server, "GET", f"/api/rules?path={DOC}")[2])
    assert got["kind"] == "resume" and got["assigned"] == "" and len(got["profiles"]) >= 10
    assert call(server, "PUT", f"/api/rules/use?path={DOC}&id=default/ats-plain")[0] == 200
    assert json.loads(call(server, "GET", f"/api/rules?path={DOC}")[2])["assigned"] == "default/ats-plain"
    text = (paths.home / DOC).read_text()
    ask = {"path": DOC, "text": text, "changes": {"rules": {"summary_chars": 5}, "design": {"accent": "#ff0000"}}}
    preview = json.loads(call(server, "POST", "/api/preview", json.dumps(ask).encode())[2])
    assert "--blue:#ff0000" in preview["html"] and any(i["where"] == "SUMMARY" for i in preview["issues"])
    body = {"name": "Mine", "base": "default/ats-plain", "rules": {"pages": 2}, "design": {}}
    assert json.loads(call(server, "POST", "/api/rules/save", json.dumps(body).encode())[2]) == {"id": "mine/mine"}
    assert call(server, "POST", "/api/rules/save", json.dumps(body).encode())[0] == 400


@pytest.mark.slow
def test_the_editors_own_controls_change_rules_and_mark_what_changed(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "editor.html",
        """
        await T.wait(() => T.$$('#lengths tr').length && T.$$('#p-rules .field').length, 15000);
        const out = {dropdowns: T.$$('.rk-sel .rk-btn').length, native: T.$$('select').filter(s => s.offsetParent !== null).length};
        T.$('.rk-sel .rk-btn').click();
        out.options = T.$$('.rk-pop:not([hidden]) [role=option]').length > 0;
        T.click('#t-rules');
        const words = T.$('[data-key=banned] .rk-type');
        words.value = 'synergy';
        words.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}));
        out.chips = T.texts('[data-key=banned] .rk-chip').some(t => t.includes('synergy'));
        out.changed = T.$$('.field.changed').map(f => f.dataset.key);
        out.axe = await T.axe(document);
        T.click('[data-key=banned] .undo');
        out.after = T.$$('.field.changed').length;
        return out;
        """,
        "#lengths",
        axe=True,
    )
    assert got["dropdowns"] >= 2 and got["native"] == 0 and got["options"] and got["chips"]
    assert got["changed"] == ["banned"] and got["after"] == 0 and got["axe"] == [], got["axe"]


@pytest.mark.slow
def test_a_run_shows_on_the_button_and_the_results_page_fills_in(server, tmp_path, monkeypatch):
    # stands in for the job watcher: writes today's live data as a run does, then stays running
    fake = (
        "import json, os, time, datetime as d; day = d.date.today().isoformat(); "
        "p = os.path.join(os.environ['RESUME_TOOLKIT_HOME'], 'jobs', 'data'); os.makedirs(p, exist_ok=True); "
        "now = int(time.time() * 1000); live = dict(running=True, phase='checking', done=2, total=5, started='09:00', "
        "updated=now, next_update_by=now + 90000); "
        "open(os.path.join(p, 'index.js'), 'w').write('window.JOBWATCH = window.JOBWATCH || {};JOBWATCH.days = [%s];' "
        "% json.dumps(day)); "
        "open(os.path.join(p, day + '.js'), 'w').write('window.JOBWATCH = window.JOBWATCH || {};JOBWATCH[%s] = %s;' "
        "% (json.dumps(day), json.dumps(dict(day=day, jobs=[], runs=[], live=live)))); "
        "print('checking', flush=True); time.sleep(40)"
    )
    monkeypatch.setattr(commands, "LAUNCH", commands.SETUP + fake)
    try:
        got = in_chrome(
            server,
            tmp_path,
            monkeypatch,
            "index.html",
            """
            await T.wait('#rtk-runbtn', 15000);
            T.click('#rtk-runbtn');
            await T.wait(() => T.$$('#rtk-profile option').length, 8000);
            T.$('#run button[type=submit]').click();
            await T.wait(() => !T.$('#liveprog').classList.contains('hidden'), 12000);
            const button = T.$('#rtk-runbtn');
            await T.wait(() => button.classList.contains('rtk-busy'), 8000);
            const out = {closed: !T.$('#rtk-run').open, label: button.textContent, progress: [T.$('#liveprog').value, T.$('#liveprog').max]};
            T.click('#livelog');
            await T.wait(() => T.$('#run').hidden, 8000);
            out.log = T.$('#rtk-run .rtk-out').textContent;
            return out;
            """,
            "#main p, #main .card, #main .empty",
        )
    finally:
        server.runner.stop()
        server.runner.wait(20)
    assert got == {"closed": True, "label": "Running…", "progress": [2, 5], "log": "checking"}


def test_asking_for_optional_files_is_not_an_error(server):
    assert call(server, "GET", "/favicon.ico")[0] == 204
    status, _, body = call(server, "GET", "/api/file?probe=1&path=jobs/marks.json")
    assert status == 200 and json.loads(body) == {"exists": False}
    status, _, body = call(server, "GET", "/api/list?probe=1&dir=reference/nowhere")
    assert status == 200 and json.loads(body) == {"missing": True}
    assert call(server, "GET", "/api/file?probe=1&path=CLAUDE.md")[0] != 200  # only the pages' own files


def test_the_documents_tab_is_marked_on_the_editor(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "editor.html",
        "return T.$$('nav.tabs [aria-current=page]').map(a => a.textContent);",
        "nav.tabs a[href='editor.html']",
    )
    assert got == ["Documents"]


def test_web_addresses_and_the_companys_own_name_are_not_skills():
    posting = "Datadog uses HTTPS and Kafka at Datadog."
    mine = "https://example.com Kafka"
    assert coverage.compare(posting, mine, ["Datadog", "Kafka"], "Datadog") == (["Kafka"], [])


@pytest.mark.slow
def test_prepare_shows_a_form_already_read(server, tmp_path, monkeypatch):
    folder = server.paths.jobs / "applications" / "acme_1234567"
    folder.mkdir(parents=True)
    (folder / "form.json").write_text(
        json.dumps(
            {"id": "1234567", "board": "acme", "platform": "greenhouse", "title": "Engineer", "url": "",
             "questions": [{"label": "Gender", "required": False, "options": [], "section": "demographic"},
                           {"label": "Email", "required": True, "options": [], "section": "application"}]}
        )
    )  # fmt: skip
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "index.html",
        """
        await T.wait(() => window.RTK_SERVER && window.RTK_SERVER.prepare);
        window.RTK_SERVER.prepare({title: 'Engineer', company: 'Acme', url: '', posting: '', request: ''});
        T.click('#rtk-prepare-form');
        await T.wait('.rtk-q', 8000);
        const head = T.text('.rtk-formbox');
        T.click('#rtk-questions-yours');
        const text = T.text('#rtk-questions-yours-p');
        T.click('#rtk-questions-todo');
        T.click('[aria-label="Add an answer to: Email"]');
        T.$('.rtk-edit textarea').value = 'jane@example.com';
        const axe = await T.axe(T.$('#rtk-prepare'));
        T.click('.rtk-edit .primary');
        await T.wait(() => T.text('#rtk-questions-todo').includes('(0)'), 8000);
        T.click('#rtk-questions-ready');
        return {text, head, axe, saved: T.text('.rtk-formbox [role=tabpanel]:not([hidden])')};
        """,
        "h1",
        axe=True,
    )
    assert "Gender" in got["text"] and "Yours to answer" in got["text"] and "Matched:" in got["head"]
    assert got["axe"] == [] and "jane@example.com" in got["saved"]


@pytest.mark.slow
def test_the_cards_own_prepare_button_passes_its_score_and_skills(server, tmp_path, monkeypatch):
    got = in_chrome(
        server,
        tmp_path,
        monkeypatch,
        "index.html",
        """
        await T.wait(() => window.RTK_SERVER && window.RTK_SERVER.prepare);
        let job = null;
        const open = window.RTK_SERVER.prepare;
        window.RTK_SERVER.prepare = j => { job = j; open(j); };
        await prepareApplication({id: 'x', title: 'Engineer', company: 'Acme', url: 'https://example.com/1', score: 81,
          score_why: ['+30 your stack'], my_skills: ['React'], lacking_skills: ['Elixir'], location: 'Remote', salary: '150K'});
        return {score: job.score, fit: T.text('#rtk-prepare-fit-p')};
        """,
        "h1",
    )
    assert got["score"] == 81
    assert (
        "Score 81 out of 100" in got["fit"] and "React" in got["fit"] and "Elixir" in got["fit"] and "+30" in got["fit"]
    )


@pytest.mark.parametrize("linked", ["home", "base"])
def test_documents_work_when_the_home_or_a_folder_in_it_is_a_link(paths, tmp_path, linked):
    """A home folder reached through a link (a synced folder, macOS's /var) used to break every document page."""
    if linked == "home":
        link = tmp_path / "link"
        link.symlink_to(paths.home, target_is_directory=True)
        paths = Paths(home=link, repo=paths.repo)
    else:
        (paths.home / "base").rename(tmp_path / "elsewhere")
        (paths.home / "base").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    srv = Server(paths, 0)
    try:
        assert "base/Resume_Base.txt" in [d["path"] for d in srv.documents()]
        found = commands.document(paths, "base/Resume_Base.txt")
        assert documents.describe(paths, found, {})["path"] == "base/Resume_Base.txt"
        found.with_suffix(".pdf").write_bytes(b"%PDF")
        assert documents.set_mark(paths, "base/Resume_Base.txt", True)["marked"]
        with pytest.raises(commands.BadRequest):
            commands.document(paths, "base/../toolkit.toml")
    finally:
        srv.server_close()


def test_a_link_in_base_that_leads_outside_is_still_not_a_document(paths, tmp_path):
    secret = tmp_path / "elsewhere.txt"
    secret.write_text("not yours")
    paths.base.mkdir(parents=True, exist_ok=True)
    (paths.base / "Linked.txt").symlink_to(secret)
    (paths.base / "Folder").symlink_to(tmp_path)
    for name in ("base/Linked.txt", "base/Folder/elsewhere.txt", "base/../../elsewhere.txt", str(secret)):
        with pytest.raises(commands.BadRequest):
            commands.document(paths, name)
