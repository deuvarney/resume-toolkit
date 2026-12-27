"""Results page: places on cards (#19) and the Errors section (#4), in headless Chrome."""

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"


def day_data(day, jobs):
    run = {"at": "09:00", "days": 1, "pages": 1, "listed": 1, "seconds": 5, "new": 1, "seen_before": 0}
    return {"day": day, "jobs": jobs, "runs": [{**run, "status": "done"}], "errors": [], "live": None}


def err(jid, status, **kw):
    rec = {
        "at": "09:00",
        "job_id": jid,
        "title": f"Engineer {jid}",
        "company": "Acme Corp",
        "source": "boards",
        "url": f"https://example.com/{jid}",
        "message": "connection reset by peer",
        "text": f"09:00: {jid} failed",
        "attempt": 1,
        "attempts_max": 3,
        "status": status,
    }
    rec.update(kw)
    return rec


def test_errors_name_the_job_link_it_and_say_what_happened(run_page, job):
    d = day_data(DAY, [job(id="a")])
    d["errors"] = ["09:00: x failed", "09:00: y failed", "09:00: z failed", "09:00: listing page 2: layout changed"]
    d["error_jobs"] = [
        err("x", "retrying", attempt=2),
        err("y", "gave_up"),
        err("z", "fixed", by="13:30"),
    ]
    got = run_page(
        {DAY: d},
        """
        const open = "#main ul.errjobs:not(.fixed) li";
        return {
          open: T.texts(open + " .errstatus"),
          titles: T.texts(open + " .errtitle"),
          links: T.$$(open + " a").map(a => a.getAttribute("href")),
          fixed: T.text("#main details[data-key='fixed-errors'] summary"),
          fixedStatus: T.texts("#main ul.errjobs.fixed .errstatus"),
          other: T.texts("#main ul.errors:not(.errjobs) li"),
          summary: T.text("#runsummary"),
        };
        """,
    )
    assert got["open"] == ["retrying next run (attempt 2 of 3)", "gave up after 3 tries"]
    assert got["titles"] == ["Engineer x — Acme Corp", "Engineer y — Acme Corp"]
    assert got["links"] == ["https://example.com/x", "https://example.com/y"]
    assert got["fixed"].startswith("Fixed since: 1 job page")
    assert got["fixedStatus"] == ["read by the 13:30 run"]
    assert got["other"] == ["09:00: listing page 2: layout changed"]  # not about one job: text, as before
    assert got["summary"].endswith("· 2 job pages couldn't be read")


def test_older_day_files_with_text_errors_still_render(run_page, job):
    d = day_data(DAY, [job(id="a")])
    d["errors"] = ["09:00: https://example.com/q: timed out"]
    got = run_page({DAY: d}, "return {other: T.texts('#main ul.errors li'), heads: T.texts('#main h2.section')};")
    assert got["other"] == ["09:00: https://example.com/q: timed out"]
    assert "Errors" in got["heads"]


def test_only_fixed_errors_need_no_errors_heading(run_page, job):
    d = day_data(DAY, [job(id="a")])
    d["errors"] = ["09:00: z failed"]
    d["error_jobs"] = [err("z", "fixed", by="13:30")]
    got = run_page(
        {DAY: d},
        "return {heads: T.texts('#main h2.section'), fold: Boolean(T.$('details[data-key=fixed-errors]'))};",
    )
    assert "Errors" not in got["heads"] and got["fold"] is True


def test_cards_list_their_places(run_page, job):
    places = [
        {"name": "Austin, TX", "us": True},
        {"name": "Toronto, Canada", "us": False},
        {"name": "London, UK", "us": False},
    ]
    got = run_page(
        {
            DAY: [
                job(id="a", location="3 Locations", locations=places),
                job(id="b", title="Other", location="8 Locations"),
            ]
        },
        """
        const chip = id => T.$('#main .card.job[data-id="' + id + '"] .chip.multi');
        return {a: chip("a").textContent, b: chip("b").textContent};
        """,
    )
    assert got["a"] == "Austin, TX · Toronto, Canada +1"
    assert got["b"] == "8 locations · places unknown"
