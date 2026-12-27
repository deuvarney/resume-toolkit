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
