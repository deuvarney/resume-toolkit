"""Run details on the results page say what happened to retried job pages (#3)."""

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"


def run(**over):
    base = {"at": "09:00", "days": 1, "pages": 2, "listed": 10, "seconds": 65, "new": 3, "seen_before": 1}
    return {**base, "status": "done", **over}


def test_run_details_show_retry_counts(run_page, job):
    runs = [
        run(),  # an older run without retry counts: unchanged text
        run(at="11:30", retry={"tried": 0, "queued": 2, "loaded": 0, "gave_up": 0, "still_failing": 0}),
        run(at="15:00", retry={"tried": 2, "queued": 0, "loaded": 1, "gave_up": 0, "still_failing": 1}),
    ]
    day = {"day": DAY, "jobs": [job(id="a")], "runs": runs, "errors": [], "live": None}
    got = run_page({DAY: day}, "return T.texts('#runbody li');")
    assert got[0].endswith("3 new, 1 already shown on earlier days")
    assert got[1].endswith("already shown on earlier days; 2 queued for the next run")
    assert got[2].endswith("already shown on earlier days; retried 2 (1 loaded, 1 still failing)")
