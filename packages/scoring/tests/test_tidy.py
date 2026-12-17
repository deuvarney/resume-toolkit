"""rtk-scoring tidy: the application-log cleanup, on made-up rows."""

import csv

from rtk_scoring import cli
from rtk_scoring.tidy import looks_garbled, tidy

COLS = ["company", "role", "salary", "applied", "updated", "status"]


def row(company="Acme", role="Staff Engineer", salary="", applied="2026-10-01", updated="", status="Pending"):
    return dict(zip(COLS, [company, role, salary, applied, updated, status], strict=True))


def test_safe_fixes():
    res = tidy(
        [
            row(company=" Acme  Corp", applied="10/02/2026"),
            row(company="Initech", status="pending"),
            row(status="Pending"),
        ],
        COLS,
    )
    assert res.columns[-1] == "url"
    assert res.rows[0]["company"] == "Acme Corp" and res.rows[0]["applied"] == "2026-10-02"
    assert res.rows[1]["status"] == "Pending"  # the file's most common spelling
    assert any("added the optional `url` column" in f for f in res.fixes)


def test_exact_duplicates_drop_but_likely_ones_only_merge_when_asked():
    rows = [row(), row(), row(role="Staff  Engineer", applied="", status=""), row(applied="2026-12-01")]
    res = tidy(rows, COLS)
    assert len(res.rows) == 3 and any("exact duplicate of line 2" in f for f in res.fixes)
    assert res.likely == []  # different applied dates: a real re-application
    res = tidy([row(updated="2026-10-09", status="Rejected"), row(salary="$150K", applied="")], COLS, merge=True)
    assert len(res.rows) == 1
    assert res.rows[0]["status"] == "Rejected" and res.rows[0]["salary"] == "$150K"


def test_garbled_rows_are_reported_not_changed():
    assert looks_garbled("Acme S$o1ft7w5a,r8e00") and not looks_garbled("B2B Payments Engineer (Web3)")
    res = tidy([row(role="Engineer S$o1ft7w5a,r8e")], COLS)
    assert res.rows[0]["role"] == "Engineer S$o1ft7w5a,r8e" and "garbled" in res.warnings[0]


def test_cli_reports_then_writes_with_backup(tmp_path, monkeypatch, capsys):
    table = tmp_path / "applications.csv"
    with table.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows([row(), row()])
    monkeypatch.setattr(cli, "table_path", lambda paths: table)
    cli.main([])
    assert "exact duplicate" in capsys.readouterr().out and table.read_text().count("Acme") == 2
    cli.main(["--write"])
    assert table.read_text().count("Acme") == 1 and list(tmp_path.glob("applications.csv.bak-*"))


def test_a_link_past_an_old_header_is_kept():
    rows = [{**row(), None: ["https://example.com/job/7"]}]  # csv.DictReader puts extras under None
    res = tidy(rows, COLS)
    assert res.rows[0]["url"] == "https://example.com/job/7"
    assert any("moved into `url`" in f for f in res.fixes) and not res.warnings
