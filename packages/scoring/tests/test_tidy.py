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


def test_optional_columns_are_checked_but_never_added():
    res = tidy([row()], COLS + ["url"])
    assert "follow_up" not in res.columns and "stages" not in res.columns
    assert not [w for w in res.warnings if "stages" in w or "follow_up" in w]

    cols = COLS + ["url", "follow_up", "stages"]
    rows = [
        {
            **row(),
            "url": "",
            "follow_up": "01/20/2026",
            "stages": "screen:2026-01-05; technical:2026-01-12:pair, take-home",
        },
        {**row(company="Globex"), "url": "", "follow_up": "soon", "stages": "phone:2026-01-05; onsite:Jan 9; oops"},
    ]
    res = tidy(rows, cols)
    assert res.columns == cols
    assert res.rows[0]["follow_up"] == "2026-01-20" and any(
        "`follow_up` '01/20/2026' → 2026-01-20" in f for f in res.fixes
    )
    warns = [w for w in res.warnings if "Globex" in w]
    assert any("`follow_up` 'soon' isn't a date" in w for w in warns)
    assert any("unknown stage 'phone'" in w for w in warns)
    assert any("'Jan 9' isn't a YYYY-MM-DD date" in w for w in warns)
    assert any("'oops' isn't stage:YYYY-MM-DD" in w for w in warns)
    assert not [w for w in res.warnings if "Acme" in w]  # a well-formed stages cell passes


def test_cli_keeps_the_optional_columns(tmp_path, monkeypatch, capsys):
    table = tmp_path / "applications.csv"
    table.write_text(
        "company,role,salary,applied,updated,status,url,follow_up,stages\n"
        "Acme,Staff Engineer,,10/01/2026,,Pending,,2026-10-20,screen:2026-10-05\n"
        "Globex,Engineer,,2026-10-02,,Pending,\n"
    )
    monkeypatch.setattr(cli, "table_path", lambda paths: table)
    cli.main(["--write"])
    assert table.read_text().splitlines() == [
        "company,role,salary,applied,updated,status,url,follow_up,stages",
        "Acme,Staff Engineer,,2026-10-01,,Pending,,2026-10-20,screen:2026-10-05",
        "Globex,Engineer,,2026-10-02,,Pending,,,",
    ]
