"""The viewer output's posting-day index (data/dates.json, JOBWATCH.posted in data/index.js)."""

import json

from rtk_core.testing import sandbox
from rtk_outputs.viewer import Viewer, post_day


def test_post_day_files_jobs_within_the_lookback():
    day = "2026-01-10"
    assert post_day({"posted_at": "2026-01-08T10:00:00"}, day) == "2026-01-08"
    assert post_day({"posted_at": "2026-01-03T10:00:00"}, day) == "2026-01-03"  # 7 days before: kept
    assert post_day({"posted_at": "2026-01-02T23:00:00"}, day) == day  # older: stays on the found day
    assert post_day({"posted_at": "2026-01-11T01:00:00"}, day) == day  # after it was found: odd, found day
    assert post_day({"posted_at": ""}, day) == day
    assert post_day({}, "dry-run") == "dry-run"


def test_index_merges_days_and_drops_missing_ones(tmp_path):
    ctx = sandbox(tmp_path)
    v = Viewer(ctx, {})
    data = ctx.paths.jobs / "data"
    cards = [
        {"status": "match", "posted_at": "2026-01-04T10:00:00"},
        {"status": "less", "posted_at": "2026-01-05T08:00:00"},
        {"status": "rejected", "posted_at": "2026-01-03T08:00:00"},  # not a card on the page
        {"status": "match", "posted_at": ""},
    ]
    state = {"runs": []}
    v.publish("2026-01-05", "2026-01-05", state, cards, None)
    index = json.loads((data / "dates.json").read_text())
    assert index == {"2026-01-05": {"2026-01-04": 1, "2026-01-05": 2}}
    v.publish("2026-01-06", "2026-01-06", state, [{"status": "match", "posted_at": "2026-01-04T00:00:00"}], None)
    js = (data / "index.js").read_text()
    posted = json.loads(js.split("JOBWATCH.posted = ", 1)[1].rstrip(";\n"))
    assert posted == {"2026-01-05": {"2026-01-04": 1, "2026-01-05": 2}, "2026-01-06": {"2026-01-04": 1}}
    (data / "2026-01-05.js").unlink()  # a day's data file removed
    v.publish("dry-run", "2026-01-06", state, cards, None)
    index = json.loads((data / "dates.json").read_text())
    assert list(index) == ["2026-01-06"]  # dry runs don't add, gone days drop out


def rec(jid, kind="retry", attempt=1):
    return {
        "at": "09:00",
        "kind": kind,
        "attempt": attempt,
        "job_id": jid,
        "title": f"Job {jid}",
        "company": "Acme",
        "url": f"https://example.com/{jid}",
        "message": "reset",
        "text": f"09:00: {jid}",
    }


def test_error_jobs_status_from_the_day_the_retry_list_and_seen(tmp_path):
    """#4: what happened to each job page that couldn't be read."""
    from rtk_outputs.viewer import error_jobs

    jobs = tmp_path / "jobs"
    jobs.mkdir()
    state = {
        "runs": [
            {"n": 1, "at": "09:00", "error_jobs": [rec("a"), rec("b"), rec("c", "gave_up", 3), rec("d")]},
            {"n": 2, "at": "13:30"},
        ],
        "matches": {"a": {"run": 2}},
        "rejected": {},
        "non_us": {},
    }
    (jobs / "retry.json").write_text(json.dumps({"jobs": {"b": {"attempts": 2}}}))
    (jobs / "seen.json").write_text(json.dumps({"ids": {"d": "2026-01-06"}}))
    got = {e["job_id"]: e for e in error_jobs(state, jobs)}
    assert (got["a"]["status"], got["a"]["by"]) == ("fixed", "13:30")
    assert (got["b"]["status"], got["b"]["attempt"]) == ("retrying", 2)
    assert got["c"]["status"] == "gave_up"
    assert (got["d"]["status"], got["d"]["day"]) == ("fixed", "2026-01-06")  # read on a later day
    assert error_jobs({"runs": [{"n": 1, "at": "09:00", "errors": ["old text"]}]}, jobs) == []  # older days
