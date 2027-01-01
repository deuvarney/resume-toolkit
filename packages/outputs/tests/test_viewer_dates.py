"""Results page: posted / found dates, grouping by posting date, date ranges (#47, #16)."""

import datetime as dt
import json

import pytest

pytestmark = pytest.mark.slow

D1, D2 = "2026-01-05", "2026-01-06"

# Show a day-menu key and wait for the page to render it.
GO = """
const go = async key => {
  location.hash = "#" + key;
  await T.wait(() => DAY === key && document.querySelector("#main h2"));
  await T.sleep(30);
  return T.ids();
};
"""


def two_days(job):
    return {
        D1: [
            job(
                id="x", company="Co X", title="X", score=70, posted_at="2026-01-03T10:00:00", found_at=f"{D1}T09:00:00"
            ),
            job(id="y", company="Co Y", title="Y", score=60, posted_at=f"{D1}T08:00:00", found_at=f"{D1}T09:00:00"),
        ],
        D2: [
            job(
                id="z", company="Co Z", title="Z", score=50, posted_at="2026-01-04T12:00:00", found_at=f"{D2}T09:00:00"
            ),
            job(
                id="w",
                company="Co W",
                title="W",
                score=40,
                posted="",
                posted_at="",
                age_minutes=99999,
                found_at=f"{D2}T09:00:00",
            ),
        ],
    }


def test_sort_posted_and_found_with_undated_last(run_page, job):
    day = [
        job(id="a", company="Co A", score=90, posted_at="2026-01-04T09:00:00", found_at=f"{D1}T09:00:00"),
        job(id="b", company="Co B", score=80, posted_at=f"{D1}T07:00:00", found_at=f"{D1}T08:00:00"),
        job(id="c", company="Co C", score=70, posted="", posted_at="", age_minutes=99999, found_at=f"{D1}T10:00:00"),
    ]
    got = run_page(
        {D1: day},
        """
        const ids = () => T.ids();
        T.$("#sort").value = "posted"; T.$("#sort").dispatchEvent(new Event("input"));
        const posted = ids();
        T.$("#sort").value = "found"; T.$("#sort").dispatchEvent(new Event("input"));
        return {posted, found: ids()};
        """,
        hash=f"{D1}&by=found",
    )
    assert got == {"posted": ["b", "a", "c"], "found": ["c", "a", "b"]}


def test_the_latest_day_shows_its_finds_when_none_were_posted_that_day(run_page, job):
    # a run just after midnight: everything it found went up the day before
    def late(i, day):
        return job(id=i, company=f"Co {i}", posted_at="2026-01-04T23:00:00", found_at=f"{day}T00:30:00")

    days = {D1: [late("a", D1)], D2: [late("b", D2), late("c", D2)]}
    got = run_page(days, GO + "return {ids: T.ids(), head: T.$('#title').textContent, older: await go('" + D1 + "')};")
    assert sorted(got["ids"]) == ["b", "c"]  # no date in the link: the latest day, and not empty
    assert "none posted on it" in got["head"]
    assert got["older"] == []  # an older day stays what was posted on it


def test_old_newest_links_mean_posted(run_page, job):
    got = run_page(
        {D1: [job(id="a", company="Co A")]},
        "return {sort: T.$('#sort').value, f: F.sort};",
        hash=f"{D1}&sort=age&by=found",
    )
    assert got == {"sort": "posted", "f": "posted"}


def test_group_by_posting_date_files_jobs_under_the_day_posted(run_page, job):
    got = run_page(
        two_days(job),
        GO
        + """
        const out = {};
        for (const k of ["2026-01-03", "2026-01-04", "D1", "D2"]) out[k] = await go(k);
        out.menu = [...T.$("#day").options].map(o => o.value);
        return out;
        """.replace("D1", D1).replace("D2", D2),
        before="window.JOBWATCH = window.JOBWATCH || {}; JOBWATCH.posted = "
        + json.dumps({D1: {"2026-01-03": 1, D1: 1}, D2: {"2026-01-04": 1, D2: 1}})
        + ";",
    )
    assert got["2026-01-03"] == ["x"]
    assert got["2026-01-04"] == ["z"]
    assert got[D1] == ["y"]
    assert got[D2] == ["w"]  # no posting date: stays on the day it was found
    assert {"2026-01-03", "2026-01-04", D1, D2, "last7", "custom", "marked"} <= set(got["menu"])


def test_found_grouping(run_page, job):
    got = run_page(two_days(job), "return T.ids();", hash=f"{D1}&by=found")
    assert got == ["x", "y"]


def test_range_by_found_and_by_posted(run_page, job):
    got = run_page(
        two_days(job),
        GO
        + """
        const byFound = await go("D1..D2");
        F.by = "posted"; T.$("#groupby").value = "posted"; T.$("#groupby").dispatchEvent(new Event("input"));
        await T.sleep(100);
        const byPosted = await go("2026-01-04..D1");
        return {byFound, byPosted, title: T.text("#title")};
        """.replace("D1", D1).replace("D2", D2),
        hash=f"{D1}&by=found",
    )
    assert got["byFound"] == ["x", "y", "z", "w"]
    assert got["byPosted"] == ["y", "z"]
    assert "Jan 4 – Jan 5" in got["title"]


def test_range_shows_a_job_once_and_marks_remember_its_file(run_page, job):
    days = two_days(job)
    days[D2].append(
        job(
            id="x",
            company="Co X",
            title="X again",
            score=70,
            posted_at="2026-01-03T10:00:00",
            found_at=f"{D2}T09:00:00",
        )
    )
    got = run_page(
        days,
        GO
        + """
        const ids = await go("D1..D2");
        T.key("j"); T.key("i");
        await T.wait(() => T.ls("jobwatch.marks") && T.ls("jobwatch.marks").x);
        return {ids, day: T.ls("jobwatch.marks").x.day};
        """.replace("D1", D1).replace("D2", D2),
        hash=f"{D1}&by=found",
    )
    assert got["ids"].count("x") == 1
    assert got["day"] == D1  # the file the card came from, not the range key


def test_card_shows_posted_and_found(run_page, job):
    got = run_page(
        {D1: [job(id="x", company="Co X", posted_at="2026-01-03T10:00:00", found_at=f"{D1}T09:00:00")]},
        "return T.text('#main .card .chip.dates');",
        hash=f"{D1}&by=found",
    )
    assert got == "Posted Jan 3 · found Jan 5"


def test_old_day_files_get_dates_from_the_run_and_listing_text(run_page, job):
    old = {
        "day": D1,
        "jobs": [job(id="old", company="Co OLD", posted="2 Days Ago", age_minutes=2880)],  # no posted_at / found_at
        "runs": [{"at": "09:00", "days": 1, "new": 1, "seen_before": 0, "status": "done"}],
        "errors": [],
        "live": None,
    }
    got = run_page(
        {D1: old},
        GO
        + """
        const chip = T.text('#main .card .chip.dates');
        T.$("#groupby").value = "posted"; T.$("#groupby").dispatchEvent(new Event("input"));
        await T.sleep(100);
        return {chip, posted: await go('2026-01-03')};
        """,
        hash=f"{D1}&by=found",
    )
    assert got["chip"] == "Posted Jan 3 · found Jan 5"
    assert got["posted"] == ["old"]


def test_within_filter_by_found_date(run_page, job):
    hour_ago = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    got = run_page(
        {
            D1: [
                # found an hour ago, posted long before
                job(id="recent", company="Co RECENT", posted_at=f"{D1}T08:00:00", found_at=hour_ago),
                job(id="old", company="Co OLD", posted_at=f"{D1}T08:00:00", found_at=f"{D1}T09:00:00"),
            ]
        },
        """
        F.withinby = "found"; F.within = 1440; syncDialog(); apply();
        const found = T.ids();
        F.withinby = "posted"; syncDialog(); apply();
        return {found, posted: T.ids()};
        """,
        hash=f"{D1}&by=found",
    )
    assert got["found"] == ["recent"]
    assert got["posted"] == []  # both were posted long ago
