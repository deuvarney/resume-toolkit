"""data/applications.js: the application log snapshot the results page reads."""

import json

from rtk_core.testing import sandbox
from rtk_outputs.viewer import Viewer, application_log


def write_log(ctx, text):
    ref = ctx.paths.home / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    (ref / "applications.csv").write_text(text)


def test_rows_paths_and_rules(tmp_path):
    ctx = sandbox(tmp_path)
    write_log(
        ctx,
        "company,role,salary,applied,updated,status,url\n"
        'Acme Corp,"Engineer, Platform",$150K,2026-01-02,,Pending,https://example.com/1\n'
        "\n"
        "Globex,Staff Engineer,,2025-11-20,2025-12-01,Interviewing,\n",
    )
    log = application_log(ctx)
    assert log["exists"] and log["header"][-1] == "url"
    assert [r["company"] for r in log["rows"]] == ["Acme Corp", "Globex"]
    assert log["rows"][0]["role"] == "Engineer, Platform" and log["rows"][0]["_n"] == 1
    assert log["rows"][1]["_n"] == 3  # the blank line is skipped but still counted
    assert log["files"]["applications"] == "reference/applications.csv"
    assert log["files"]["layoff"].endswith("layoffs/manual.csv")
    assert log["rules"]["stale_pending_days"] > 0 and "table" not in log["rules"]


def test_old_header_keeps_a_trailing_link(tmp_path):
    ctx = sandbox(tmp_path)
    write_log(
        ctx,
        "company,role,salary,applied,updated,status\nAcme Corp,Engineer,,2026-01-02,,Pending,https://example.com/9\n",
    )
    assert application_log(ctx)["rows"][0]["url"] == "https://example.com/9"


def test_no_log_yet(tmp_path):
    log = application_log(sandbox(tmp_path))
    assert log["rows"] == [] and log["exists"] is False


def test_publish_writes_the_data_file(tmp_path):
    ctx = sandbox(tmp_path)
    write_log(ctx, "company,role,salary,applied,updated,status,url\nAcme Corp,Engineer,,2026-01-02,,Pending,\n")
    v = Viewer(ctx, {})
    v.publish("2026-01-05", "2026-01-05", {"runs": []}, [], None)
    text = (ctx.paths.jobs / "data" / "applications.js").read_text()
    data = json.loads(text.split("JOBWATCH.applications = ", 1)[1].rstrip().rstrip(";"))
    assert data["rows"][0]["company"] == "Acme Corp"
