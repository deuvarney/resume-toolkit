"""rtk-signals: name matching, CSV loading, rating expiry and scoring.
All companies and numbers here are made up."""

import datetime as dt

import pytest

from rtk_signals import core as cs

TODAY = dt.date(2026, 12, 16)


@pytest.mark.parametrize(
    "name, key",
    [
        ("The Acme Co., Inc.", "acme"),
        ("Acme Corporation", "acme"),
        ("Smith & Jones LLC", "smith and jones"),
        ("  ", ""),
    ],
)
def test_norm(name, key):
    assert cs.norm(name) == key


@pytest.mark.parametrize(
    "a, b, same",
    [
        ("Acme", "Acme, Inc.", True),
        ("Akamai", "Akamai Technologies", True),  # only generic words added
        ("Amazon", "Amazon.com Services LLC", True),
        ("Apple", "Apple Leisure Group", False),  # real extra words: different company
        ("Affirm", "Affirmed Housing", False),  # prefix of a word, not a word
        ("Acme", "", False),
    ],
)
def test_same_company(a, b, same):
    assert cs.same_company(cs.norm(a), cs.norm(b)) is same


@pytest.mark.parametrize(
    "text, date",
    [
        ("2026-03-10", dt.date(2026, 3, 10)),
        ("2026-03-10T09:00:00Z", dt.date(2026, 3, 10)),
        ("06/02/2026", dt.date(2026, 6, 2)),
        ("Sep 3, 2026", dt.date(2026, 9, 3)),
        ("Sep 3 2026", dt.date(2026, 9, 3)),
        ("not a date", None),
        ("", None),
    ],
)
def test_parse_date(text, date):
    assert cs.parse_date(text) == date


def _cfg(tmp_path, ratings=None, layoffs=None, **over):
    """Write the given CSV texts and return a config pointing at them."""
    (tmp_path / "layoffs").mkdir(exist_ok=True)
    if ratings is not None:
        (tmp_path / "ratings.csv").write_text("company,source,rating,reviews,checked,url,notes\n" + ratings)
    for name, text in (layoffs or {}).items():
        (tmp_path / "layoffs" / name).write_text(text)
    cfg = {
        "ratings_file": str(tmp_path / "ratings.csv"),
        "layoffs_dir": str(tmp_path / "layoffs"),
        "stale_after_days": 90,
        "low_rating": 3.5,
        "min_reviews": 25,
        "neutral_rating": 3.5,
        "points_per_star": 4,
        "points_max": 8,
        "layoff_window_days": 365,
        "layoff_penalty": 0,
    }
    cfg.update(over)
    return cfg


RATINGS = """Acme,Glassdoor,4.2,1200,2026-12-10,https://example.com/acme,
Acme,Glassdoor,3.0,900,2026-01-05,,older row from the same source
Acme,Indeed,3.9,12,2026-11-01,,
Lowco,Glassdoor,3.1,40,2026-12-01,,
Oldco,Glassdoor,4.5,200,2026-06-01,,
Nofind,Glassdoor,not found,,2026-12-16,,looked, nothing there
"""


def test_newest_row_per_source_wins(tmp_path):
    cfg = _cfg(tmp_path, RATINGS)
    s = cs.summarize("Acme", cs.load(cfg), cfg, TODAY)
    assert [(r["source"], r["rating"], r["reviews"]) for r in s["ratings"]] == [
        ("Glassdoor", 4.2, 1200),
        ("Indeed", 3.9, 12),
    ]


def test_low_and_stale_flags(tmp_path):
    cfg = _cfg(tmp_path, RATINGS)
    sig = cs.load(cfg)
    assert cs.summarize("Lowco", sig, cfg, TODAY)["ratings"][0]["low"] is True
    old = cs.summarize("Oldco", sig, cfg, TODAY)["ratings"][0]
    assert old["stale"] is True  # 198 days old, limit 90


def test_not_found_rows_are_not_ratings(tmp_path):
    cfg = _cfg(tmp_path, RATINGS)
    assert cs.summarize("Nofind", cs.load(cfg), cfg, TODAY)["ratings"] == []


def test_only_https_urls_kept(tmp_path):
    cfg = _cfg(tmp_path, "Acme,Glassdoor,4.0,100,2026-12-01,javascript:alert(1),\n")
    assert cs.summarize("Acme", cs.load(cfg), cfg, TODAY)["ratings"][0]["url"] == ""


def test_score_uses_fresh_rating_with_enough_reviews(tmp_path):
    cfg = _cfg(tmp_path, RATINGS)
    sig = cs.load(cfg)
    pts, why = cs.score(cs.summarize("Acme", sig, cfg, TODAY), cfg)
    assert round(pts, 1) == 2.8 and why == ["+3 Glassdoor rating 4.2"]  # (4.2 - 3.5) x 4
    assert cs.score(cs.summarize("Lowco", sig, cfg, TODAY), cfg)[0] < 0
    assert cs.score(cs.summarize("Oldco", sig, cfg, TODAY), cfg) == (0.0, [])  # stale: not scored


def test_score_is_capped(tmp_path):
    cfg = _cfg(tmp_path, "Topco,Glassdoor,5.0,500,2026-12-01,,\nBadco,Glassdoor,1.0,500,2026-12-01,,\n")
    sig = cs.load(cfg)
    assert cs.score(cs.summarize("Topco", sig, cfg, TODAY), cfg)[0] == 6.0  # (5.0-3.5)x4, under the cap
    assert cs.score(cs.summarize("Badco", sig, cfg, TODAY), cfg)[0] == -8  # (1.0-3.5)x4 = -10, capped


WARN = """Company,Notice Date,Number of Workers,State
"Acme, Inc.",06/02/2026,120,CA
Acme Technologies Inc,2026-03-10,85,MA
Acme Technologies Inc,2024-01-01,40,MA
Acme Leisure Group,2026-05-01,30,TX
"""


def test_layoffs_auto_detect_and_window(tmp_path):
    report = []
    cfg = _cfg(tmp_path, "", {"warn.csv": WARN})
    idx = cs.load_layoffs(cfg, report)
    assert len(idx) == 4 and "company='Company'" in report[0]
    L = cs.summarize("Acme", {"ratings": cs.Index(), "layoffs": idx}, cfg, TODAY)["layoffs"]
    assert (L["events"], L["workers"], L["latest"]) == (2, 205, "Jun 2026")  # 2024 one is outside 365 days
    assert "Acme Leisure Group" not in L["names"]


def test_layoff_penalty_off_by_default(tmp_path):
    cfg = _cfg(tmp_path, "", {"warn.csv": WARN})
    s = cs.summarize("Acme", cs.load(cfg), cfg, TODAY)
    assert cs.score(s, cfg) == (0.0, [])
    assert cs.score(s, dict(cfg, layoff_penalty=5))[0] == -5


def test_undetected_columns_are_reported_then_overridable(tmp_path):
    odd = "Employer Legal Name,Received,Headcount\nAcme Inc,Sep 3 2026,25\n"
    cfg = _cfg(tmp_path, "", {"odd.csv": odd})
    report = []
    assert len(cs.load_layoffs(cfg, report)) == 0 and "SKIPPED" in report[0]
    cfg["layoff_files"] = {"odd.csv": {"source": "WARN", "company": "Employer Legal Name", "date": "Received"}}
    idx = cs.load_layoffs(cfg)
    assert len(idx) == 1 and idx.find("Acme")[0]["count"] == 25


def test_due_for_lookup_groups(tmp_path):
    cfg = _cfg(tmp_path, RATINGS)
    sig = cs.load(cfg)
    names = ["Acme", "Oldco", "Nofind", "Newco"]
    assert cs.due_for_lookup(names, sig, cfg, TODAY) == {"never": ["Newco"], "stale": ["Oldco"], "recheck": []}
    later = TODAY + dt.timedelta(days=100)
    assert cs.due_for_lookup(names, sig, cfg, later) == {
        "never": ["Newco"],
        "stale": ["Acme", "Oldco"],
        "recheck": ["Nofind"],
    }


def test_missing_files_mean_no_signals(tmp_path):
    cfg = {"ratings_file": str(tmp_path / "nope.csv"), "layoffs_dir": str(tmp_path / "nope")}
    sig = cs.load(cfg)
    assert cs.summarize("Acme", sig, cfg, TODAY) == {"ratings": [], "layoffs": None}
