"""The engine with a fake source and the standard checks/scorers/outputs (sample
settings), in a sandboxed home folder: saving, dedupe, Ctrl-C and crash
recovery, live page data, --rebuild, the startup line, cross-source links."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from rtk_core.api import Filters, Output, Page, RateLimited, Source
from rtk_core.plugins import create
from rtk_core.testing import sandbox
from rtk_jobwatch import cli
from rtk_jobwatch.engine import Pipeline, run

GOOD = ["## Requirements", "• 5+ years of TypeScript and React", "• Python"]
GO = ["## Requirements", "• 5+ years of Go"]


def fake_jobs(base=1000):
    def job(n, title, location="Remote, USA", company=None):
        return {
            "id": str(base + n),
            "title": title,
            "company": company or f"Co{n}",
            "url": f"https://example.com/job/{base + n}",
            "location": location,
            "workplace": "Remote",
            "level": "Senior level",
            "salary": "150K-190K Annually",
            "posted": "2 Hours Ago",
            "top_skills": "TypeScript, React",
            "industries": [],
        }

    return [
        job(0, "Senior Software Engineer"),
        job(1, "Staff Software Engineer"),
        job(2, "Senior Backend Engineer"),  # its description requires Go
        job(3, "Senior Go Software Engineer"),  # rejected on the title, never fetched
        job(4, "Senior Software Engineer", "Toronto, ON, CAN"),  # outside the US, never fetched
        job(5, "Senior Data Engineer"),
    ]  # fails the title filter


class FakeSource(Source):
    name = "fake"
    max_pages = 5
    description = "fake"

    def __init__(self, ctx, jobs, raise_on=None, exc=KeyboardInterrupt, wait_on=None, list_error_on=None, name="fake"):
        self.jobs, self.raise_on, self.exc, self.wait_on, self.list_error_on = (
            jobs,
            raise_on,
            exc,
            wait_on,
            list_error_on,
        )
        self.fetched = []
        self.name = name
        super().__init__(ctx, {})

    def pages(self, days, max_pages):
        half = len(self.jobs) // 2
        for n, chunk in ((1, self.jobs[:half]), (2, self.jobs[half:])):
            if self.list_error_on == n:
                raise RuntimeError("listing layout changed")
            yield Page(n, 2, [dict(j) for j in chunk])

    def details(self, job):
        self.fetched.append(job["url"])
        if self.raise_on and len(self.fetched) == self.raise_on:
            raise self.exc("stop") if self.exc is not KeyboardInterrupt else KeyboardInterrupt()
        if self.wait_on and len(self.fetched) == self.wait_on:
            self.ctx.wait(120)
        return (GO if job["id"].endswith("2") else GOOD), {"hq": "Somewhere, CA", "employees": 50}


class Spy(Output):
    name = "spy"

    def __init__(self, ctx):
        self.live = []
        super().__init__(ctx, {})

    def publish(self, label, day, state, views, live):
        self.live.append(json.loads(json.dumps(live)) if live else None)


def pipeline(ctx, *sources, spy=None):
    prof = ctx.config.profile("default")
    make = lambda kind, key: [create(kind, n, ctx) for n in prof[key]]  # noqa: E731
    outputs = make("output", "outputs") + ([spy] if spy else [])
    return Pipeline(sources, make("check", "checks"), make("scorer", "scorers"), outputs, "default", ctx.paths.jobs)


@pytest.fixture
def ctx(tmp_path):
    yield sandbox(tmp_path)
    from rtk_jobwatch.engine import log

    for h in log.handlers[:]:
        log.removeHandler(h)
        h.close()


def state_of(ctx):
    return json.loads((ctx.paths.jobs / f"{ctx.today.isoformat()}.json").read_text())


def page_data(ctx, label):
    line = (ctx.paths.jobs / "data" / f"{label}.js").read_text().splitlines()[1]
    return json.loads(line.split(" = ", 1)[1].rstrip(";"))


def go(ctx, src, spy=None, **kw):
    return run(ctx, pipeline(ctx, src, spy=spy), 1, 5, no_open=True, **kw)


def test_normal_run(ctx, capsys):
    src = FakeSource(ctx, fake_jobs())
    url = go(ctx, src)
    s = state_of(ctx)
    assert sorted(s["matches"]) == ["1000", "1001"]
    assert sorted(s["rejected"]) == ["1002", "1003"]  # Go in requirements; Go in title
    assert sorted(s["non_us"]) == ["1004"]
    assert len(src.fetched) == 3  # title-rejected and non-US jobs aren't fetched
    r = s["runs"][-1]
    assert (r["status"], r["new"], r["listed"], r["pages"], r["profile"]) == ("done", 5, 6, 2, "default")
    jobs = ctx.paths.jobs
    assert sorted(json.loads((jobs / "seen.json").read_text())["ids"]) == [str(1000 + i) for i in range(5)]
    assert (jobs / f"{ctx.today}.md").exists() and (jobs / "postings" / "1000.md").exists()
    assert not list(jobs.rglob("*.tmp"))
    data = page_data(ctx, ctx.today.isoformat())
    assert data["live"]["phase"] == "done" and {v["source"] for v in data["jobs"]} == {"fake"}
    assert capsys.readouterr().out.strip() == f"Results: {url}"


def test_live_updates_during_run(ctx):
    spy = Spy(ctx)
    go(ctx, FakeSource(ctx, fake_jobs(), wait_on=2), spy=spy)
    phases = [p["phase"] for p in spy.live if p]
    assert phases[0] == "listing" and phases[-1] == "done" and "waiting" in phases and "checking" in phases
    checking = [p["done"] for p in spy.live if p and p["phase"] == "checking"]
    assert checking == sorted(checking) and checking[-1] == 3
    waiting = next(p for p in spy.live if p and p["phase"] == "waiting")
    assert waiting["wait_seconds"] == 120 and waiting["next_update_by"] > waiting["updated"] + 120_000
    assert "wait_seconds" not in spy.live[spy.live.index(waiting) + 1]


def test_second_run_skips_jobs_seen_today(ctx):
    go(ctx, FakeSource(ctx, fake_jobs()))
    src = FakeSource(ctx, fake_jobs())
    go(ctx, src)
    s = state_of(ctx)
    assert src.fetched == [] and [r["new"] for r in s["runs"]] == [5, 0] and s["runs"][1]["earlier_today"] == 5


def test_ctrl_c_keeps_checked_jobs(ctx, capsys):
    with pytest.raises(SystemExit) as e:
        go(ctx, FakeSource(ctx, fake_jobs(), raise_on=2))
    assert e.value.code == 130
    s, seen = state_of(ctx), json.loads((ctx.paths.jobs / "seen.json").read_text())["ids"]
    assert s["runs"][-1]["status"] == "stopped" and "1000" in s["matches"] and "1000" in seen
    assert "1001" not in seen and "1002" not in seen
    assert page_data(ctx, ctx.today.isoformat())["live"]["phase"] == "stopped"
    assert "stopped after" in capsys.readouterr().err


def test_rate_limit_while_checking_stops_politely(ctx):
    go(ctx, FakeSource(ctx, fake_jobs(), raise_on=2, exc=RateLimited))
    r = state_of(ctx)["runs"][-1]
    assert r["status"] == "done" and any("2 jobs left unchecked" in e for e in r["errors"])


def test_listing_error_is_recorded_and_run_continues(ctx):
    src = FakeSource(ctx, fake_jobs(), list_error_on=2)
    go(ctx, src)
    r = state_of(ctx)["runs"][-1]
    assert r["status"] == "done" and any("listing page 2: listing layout changed" in e for e in r["errors"])
    assert r["listed"] == 3


def test_crash_is_recorded_and_reraised(ctx, monkeypatch):
    pipe = pipeline(ctx, FakeSource(ctx, fake_jobs()))
    stack = next(c for c in pipe.checks if c.name == "stack")
    monkeypatch.setattr(stack, "check", lambda job, lines: (_ for _ in ()).throw(RuntimeError("check broke")))
    with pytest.raises(RuntimeError):
        run(ctx, pipe, 1, 5, no_open=True)
    r = state_of(ctx)["runs"][-1]
    assert r["status"] == "stopped" and any("check broke" in e for e in r["errors"])


def test_dry_run_saves_no_state(tmp_path):
    ctx = sandbox(tmp_path, dry_run=True)
    go(ctx, FakeSource(ctx, fake_jobs()))
    jobs = ctx.paths.jobs
    assert not (jobs / "seen.json").exists() and not (jobs / f"{ctx.today}.json").exists()
    assert (jobs / "dry-run.md").exists() and (jobs / "data" / "dry-run.js").exists()


def test_cross_source_link(ctx):
    a = FakeSource(ctx, fake_jobs()[:2], name="fake")
    b = FakeSource(ctx, [dict(fake_jobs()[0], id="b:1", url="https://boards.example/1")], name="other")
    go(ctx, a)
    run(ctx, pipeline(ctx, a, b), 1, 5, no_open=True)
    views = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}
    assert views["b:1"]["also_on"] == [{"source": "fake", "url": "https://example.com/job/1000"}]
    assert views["1000"]["also_on"][0]["source"] == "other"
    assert "also_on" not in views["1001"]


def test_linked_cards_fill_each_others_gaps(ctx):
    # the same job on another source, with no salary or top skills of its own
    bare = dict(fake_jobs()[0], id="b:1", url="https://boards.example/1", salary="", top_skills="", level="")
    a, b = FakeSource(ctx, fake_jobs()[:1], name="fake"), FakeSource(ctx, [bare], name="other")
    run(ctx, pipeline(ctx, a, b), 1, 5, no_open=True)
    views = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}
    got = views["b:1"]
    assert got["salary"] == "150K-190K Annually" and got["salary_low"] == 150000 and got["level"] == "Senior level"
    assert set(got["skills"]) >= {"TypeScript", "React"}
    assert {"field": "salary", "source": "fake"} in got["combined"]
    assert views["b:1"]["score"] == views["1000"]["score"]  # same job, same score, whichever source found it
    assert "combined" not in views["1000"]  # it had everything already


def test_workplace_filter_and_max_jobs(ctx):
    jobs = fake_jobs()[:2] + [dict(fake_jobs()[0], id="1010", workplace="Hybrid", url="https://example.com/job/1010")]
    src = FakeSource(ctx, jobs)
    pipe = pipeline(ctx, src)
    pipe.set_filters(None, workplace="fully_remote", max_jobs=1)
    run(ctx, pipe, 1, 5, no_open=True)
    s = state_of(ctx)
    assert list(s["matches"]) == ["1000"] and len(src.fetched) == 1
    assert (s["runs"][-1]["filtered"], s["runs"][-1]["held_back"]) == (1, 1)
    run(ctx, pipe, 1, 5, no_open=True)  # the held-back job wasn't marked seen: a later run opens it
    assert sorted(state_of(ctx)["matches"]) == ["1000", "1001"]


def test_max_jobs_is_shared_across_groups():
    from rtk_jobwatch.engine import cap_jobs

    jobs = [{"id": f"a{i}", "source": "s", "group": "a"} for i in range(5)] + [
        {"id": "b0", "source": "s", "group": "b"},
        {"id": "c0", "source": "s", "group": "c"},
        {"id": "x0", "source": "other"},
    ]
    got = [j["id"] for j in cap_jobs(jobs, {"s": 4})]
    assert got == ["a0", "a1", "b0", "c0", "x0"]  # round-robin a, b, c, a; listing order kept
    assert len(cap_jobs(jobs, {})) == len(jobs)


def test_saved_postings_are_backfilled_as_reposts(ctx):
    import datetime as dt

    run(ctx, pipeline(ctx, TextSource(ctx, fake_jobs()[:1])), 1, 5, no_open=True)
    seen_file = ctx.paths.jobs / "seen.json"
    seen = json.loads(seen_file.read_text())
    seen.pop("texts"), seen.pop("texts_backfilled")  # as if saved before fingerprints existed
    seen_file.write_text(json.dumps(seen))
    ctx.today = ctx.today + dt.timedelta(days=1)
    again = [dict(fake_jobs()[0], id="3000", url="https://example.com/job/3000")]
    run(ctx, pipeline(ctx, TextSource(ctx, again)), 1, 5, no_open=True)
    assert state_of(ctx)["matches"]["3000"]["repost_of"]["id"] == "1000"
    assert json.loads(seen_file.read_text())["texts_backfilled"] is True


def test_filters_merge_and_validate(ctx):
    base = Filters.from_dict({"workplace": "remote", "max_jobs": 5})
    assert Filters.from_dict({"max_jobs": 2}, base) == Filters(workplace="remote", max_jobs=2)
    assert Filters(workplace="fully_remote").workplace_ok("Remote")
    assert not Filters(workplace="fully_remote").workplace_ok("Remote or Hybrid")
    remote = Filters(workplace="remote")
    assert remote.workplace_ok("In-Office or Remote") and remote.workplace_ok("")
    for bad in ({"workplace": "mars"}, {"colour": "red"}, {"max_jobs": -1}):
        with pytest.raises(ValueError):
            Filters.from_dict(bad)


LONG = "## About the role\n" + " ".join(f"word{i}" for i in range(80))


class TextSource(FakeSource):
    """Every job gets a long description: the same one unless `texts` says otherwise."""

    def __init__(self, ctx, jobs, texts=None, name="fake"):
        self.texts = texts or {}
        super().__init__(ctx, jobs, name=name)

    def details(self, job):
        self.fetched.append(job["url"])
        return self.texts.get(job["id"], LONG).split("\n") + GOOD, {}


def test_same_text_is_flagged_not_hidden(ctx):
    a = fake_jobs()[:2]  # two listings, word-for-word the same description
    other = [dict(fake_jobs()[0], id="b:9", title="Software Engineer III", url="https://boards.example/9")]
    run(ctx, pipeline(ctx, TextSource(ctx, a), TextSource(ctx, other, name="other")), 1, 5, no_open=True)
    views = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}
    assert [o["id"] for o in views["1000"]["same_text"]] == ["1001"]
    assert [o["id"] for o in views["1001"]["same_text"]] == ["1000"]
    # another source with the same text is linked even though the title differs
    assert {"source": "other", "url": "https://boards.example/9"} in views["1000"]["also_on"]
    assert views["b:9"]["also_on"] and "same_text" not in views["b:9"]


def test_repost_on_a_later_day_is_flagged(ctx):
    import datetime as dt

    run(ctx, pipeline(ctx, TextSource(ctx, fake_jobs()[:1])), 1, 5, no_open=True)
    ctx.today = ctx.today + dt.timedelta(days=1)
    again = [dict(fake_jobs()[0], id="2000", url="https://example.com/job/2000")]
    run(ctx, pipeline(ctx, TextSource(ctx, again)), 1, 5, no_open=True)
    j = state_of(ctx)["matches"]["2000"]
    assert j["repost_of"]["id"] == "1000" and j["repost_of"]["day"] < ctx.today.isoformat()


def test_cli_startup_line_and_rebuild(ctx, capsys):
    pipe = pipeline(ctx, FakeSource(ctx, fake_jobs()))
    (ctx.paths.home / "toolkit.toml").write_text(ctx.config.path.read_text())
    cli.main(["--days", "3", "--max-pages", "9999", "--no-open"], paths=ctx.paths, pipeline=pipe)
    err = capsys.readouterr().err
    assert "profile default | last 3 days (set) | up to 5 listing pages (set, capped from 9999)" in err
    assert "sources: fake" in err
    (ctx.paths.jobs / "data" / f"{ctx.today}.js").unlink()
    cli.main(["--rebuild", "--no-open"], paths=ctx.paths, pipeline=pipe)
    assert page_data(ctx, ctx.today.isoformat())["jobs"] and "rebuilt" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="no saved results"):
        cli.main(["--rebuild", "2001-01-01"], paths=ctx.paths, pipeline=pipe)
    with pytest.raises(SystemExit, match="wants a day"):
        cli.main(["--rebuild", "yesterday"], paths=ctx.paths, pipeline=pipe)


CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


@pytest.mark.slow
@pytest.mark.skipif(not Path(CHROME).exists(), reason="needs Google Chrome")
def test_page_renders_in_chrome(ctx):
    # by found date: the fake jobs say "2 Hours Ago", which is yesterday when this runs just after midnight
    url = go(ctx, FakeSource(ctx, fake_jobs())) + "&by=found"

    def dom(u):
        return subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=5000", "--dump-dom", u],
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout

    page = dom(url)
    assert page.count('class="card job') == 2 and "Showing all 2 jobs (2 matches + 0 less preferred)" in page
    assert 'aria-label="Research the company"' in page and 'aria-label="No rating"' in page
    assert 'class="chip mine"' in page
    # the page's own tooltips, never the browser's
    assert 'data-tip="1"' in page and ' title="' not in page.split("<main", 1)[1]
    # filters ride in the URL: nothing scores above 100
    page = dom(url + "&score=101")
    assert "Showing 0 of 2 jobs" in page and "Score 101+" in page
    assert "Your filters hide all 2 jobs on this day." in page  # said, not just empty sections
    # one run today: "new this run" means nothing and must not hide every job
    page = dom(url + "&new=1")
    assert "Showing all 2 jobs" in page and "Your filters hide" not in page.split("<script", 1)[0]


@pytest.mark.slow
@pytest.mark.skipif(not shutil.which("uv"), reason="the wrapper runs through uv")
def test_wrapper_help_and_bad_args():
    root = Path(__file__).resolve().parents[3]
    r = subprocess.run([str(root / "scripts" / "jobwatch.sh"), "--help"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "--profile" in r.stdout and "--rebuild" in r.stdout
    r = subprocess.run([str(root / "scripts" / "jobwatch.sh"), "--bogus"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and "unrecognized arguments: --bogus" in r.stderr


def test_card_carries_the_company_application_link(ctx):
    jobs = [dict(fake_jobs()[0], apply_url="https://careers.example.com/apply/1"), fake_jobs()[1]]
    run(ctx, pipeline(ctx, FakeSource(ctx, jobs)), 1, 5, no_open=True)
    views = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}
    assert views["1000"]["apply_url"] == "https://careers.example.com/apply/1"
    assert views["1001"]["apply_url"] == ""


def test_jobs_get_absolute_posted_and_found_dates(ctx):
    """#47: found_at = the run's start; posted_at from the listing's "2 Hours Ago"."""
    import datetime as dt

    go(ctx, FakeSource(ctx, fake_jobs()))
    s = state_of(ctx)
    run_start = dt.datetime.fromisoformat(s["runs"][-1]["started_at"])
    for j in s["matches"].values():
        assert j["found_at"] == s["runs"][-1]["started_at"]
        assert dt.datetime.fromisoformat(j["posted_at"]) == run_start - dt.timedelta(hours=2)
    cards = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}
    assert cards["1000"]["posted_at"] and cards["1000"]["found_at"] == s["runs"][-1]["started_at"]
    index = (ctx.paths.jobs / "data" / "index.js").read_text()
    assert "JOBWATCH.posted = " in index and ctx.today.isoformat() in index


def test_old_day_files_get_dates_backfilled(ctx):
    """A day saved before #47 (no found_at / posted_at): dates come from its run record."""
    pipe = pipeline(ctx)
    old = {"id": "1", "title": "Engineer", "company": "Acme", "posted": "1 Days Ago", "run": 1, "check": {}}
    state = {"matches": {"1": old}, "rejected": {}, "non_us": {}, "runs": [{"n": 1, "at": "09:30"}]}
    (v,) = pipe.views(state, "2026-01-05")
    assert v["found_at"] == "2026-01-05T09:30:00"
    assert v["posted_at"] == "2026-01-04T09:30:00"
    (v,) = pipe.views(state)  # no day known: nothing to backfill from, and no crash
    assert v["found_at"] == "" and v["posted_at"] == ""
