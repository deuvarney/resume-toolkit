"""The engine with a fake source and the standard checks/scorers/outputs (sample
settings), in a sandboxed home folder: saving, dedupe, Ctrl-C and crash
recovery, live page data, --rebuild, the startup line, cross-source links."""

import datetime as dt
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
    assert "Research the company" in page and 'aria-label="No rating"' in page  # research links: the card's More menu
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


# ------------------------------------------------- retry list for failed pages (#3)
class FlakySource(FakeSource):
    """Lists `jobs`; details() fails for the ids in `fail` (id -> how many times),
    and raises RateLimited once `cap` pages have been fetched this run."""

    def __init__(self, ctx, jobs, fail=None, cap=None, name="fake"):
        super().__init__(ctx, jobs, name=name)
        self.fail, self.cap = dict(fail or {}), cap

    def details(self, job):
        if self.cap is not None and len(self.fetched) >= self.cap:
            raise RateLimited("request cap reached")
        self.fetched.append(job["id"])
        if self.fail.get(job["id"]):
            self.fail[job["id"]] -= 1
            raise ConnectionResetError("connection reset by peer")
        return GOOD, {}


def retry_list(ctx):
    path = ctx.paths.jobs / "retry.json"
    return json.loads(path.read_text())["jobs"] if path.exists() else {}


def two_jobs():
    return [j for j in fake_jobs() if j["id"] in ("1000", "1001")]


def test_failed_page_is_retried_next_run_even_if_not_listed_again(ctx):
    go(ctx, FlakySource(ctx, two_jobs(), fail={"1001": 1}))
    s = state_of(ctx)
    assert sorted(s["matches"]) == ["1000"]
    assert any(
        "1001: connection reset by peer (queued for retry, attempt 1 of 3)" in e for e in s["runs"][-1]["errors"]
    )
    entry = retry_list(ctx)["1001"]
    assert (entry["attempts"], entry["source"], entry["first_failed"]) == (1, "fake", ctx.today.isoformat())
    assert s["runs"][-1]["retry"]["queued"] == 1

    later = FlakySource(ctx, [])  # a shorter window: the job isn't listed any more
    go(ctx, later)
    s = state_of(ctx)
    assert later.fetched == ["1001"] and "1001" in s["matches"]
    assert retry_list(ctx) == {}
    r = s["runs"][-1]["retry"]
    assert (r["tried"], r["loaded"], r["still_failing"]) == (1, 1, 0)
    data = page_data(ctx, ctx.today.isoformat())
    assert data["runs"][-1]["retry"]["loaded"] == 1  # the page's run details get the counts


def test_retry_gives_up_after_three_attempts(ctx):
    go(ctx, FlakySource(ctx, two_jobs(), fail={"1001": 99}))
    for _ in range(2):
        go(ctx, FlakySource(ctx, [], fail={"1001": 99}))
    s = state_of(ctx)
    assert retry_list(ctx) == {}
    assert any("(gave up after 3 attempts)" in e for e in s["runs"][-1]["errors"])
    assert s["runs"][1]["retry"]["still_failing"] == 1 and s["runs"][-1]["retry"]["gave_up"] == 1
    last = FlakySource(ctx, [])
    go(ctx, last)
    assert last.fetched == []  # not tried again


def test_retry_entries_already_seen_or_too_old_are_dropped(ctx):
    jobs = ctx.paths.jobs
    jobs.mkdir(parents=True, exist_ok=True)
    old_day = (ctx.today - dt.timedelta(days=8)).isoformat()
    job = dict(two_jobs()[0], source="fake")
    (jobs / "seen.json").write_text(json.dumps({"ids": {"1000": ctx.today.isoformat()}}))
    (jobs / "retry.json").write_text(
        json.dumps(
            {
                "jobs": {
                    "1000": {"job": job, "source": "fake", "attempts": 1, "first_failed": ctx.today.isoformat()},
                    "1001": {
                        "job": dict(job, id="1001", url="https://example.com/job/1001"),
                        "source": "fake",
                        "attempts": 1,
                        "first_failed": old_day,
                    },
                }
            }
        )
    )
    src = FlakySource(ctx, [])
    go(ctx, src)
    assert src.fetched == [] and retry_list(ctx) == {}
    r = state_of(ctx)["runs"][-1]
    assert r["retry"]["gave_up"] == 1 and any("1001: gave up after 1 attempts" in e for e in r["errors"])


def test_rate_limited_leftovers_are_queued_without_an_attempt(ctx):
    src = FlakySource(ctx, two_jobs(), cap=1)
    go(ctx, src)
    s = state_of(ctx)
    assert src.fetched == ["1000"] and sorted(s["matches"]) == ["1000"]
    assert any("1 jobs left unchecked (they'll be retried next run)" in e for e in s["runs"][-1]["errors"])
    assert retry_list(ctx)["1001"]["attempts"] == 0
    nxt = FlakySource(ctx, [])
    go(ctx, nxt)
    assert nxt.fetched == ["1001"] and retry_list(ctx) == {}


def test_retries_go_first_and_count_toward_the_request_cap(ctx):
    go(ctx, FlakySource(ctx, two_jobs()[1:], fail={"1001": 1}))
    newer = [dict(two_jobs()[0], id="2000", url="https://example.com/job/2000")]
    src = FlakySource(ctx, newer, cap=1)  # room for one page this run
    go(ctx, src)
    assert src.fetched == ["1001"]  # the retry went first and used the cap
    assert set(retry_list(ctx)) == {"2000"}  # the new job waits, queued without an attempt


def test_retry_list_skips_sources_not_in_this_run(ctx):
    go(ctx, FlakySource(ctx, two_jobs(), fail={"1001": 1}, name="other"))
    src = FlakySource(ctx, [], name="fake")
    go(ctx, src)
    assert src.fetched == [] and retry_list(ctx)["1001"]["source"] == "other"  # kept for its own source


@pytest.mark.parametrize("content", ["not json{", "[1, 2]", '{"jobs": [1]}', '{"jobs": {"x": {"job": 5}}}'])
def test_unreadable_retry_list_is_ignored(ctx, content):
    ctx.paths.jobs.mkdir(parents=True, exist_ok=True)
    (ctx.paths.jobs / "retry.json").write_text(content)
    src = FlakySource(ctx, two_jobs())
    go(ctx, src)
    assert sorted(src.fetched) == ["1000", "1001"] and retry_list(ctx) == {}


def test_dry_run_never_reads_or_writes_the_retry_list(tmp_path):
    ctx = sandbox(tmp_path, dry_run=True)
    ctx.paths.jobs.mkdir(parents=True, exist_ok=True)
    job = dict(two_jobs()[1], source="fake")
    (ctx.paths.jobs / "retry.json").write_text(
        json.dumps({"jobs": {"1001": {"job": job, "source": "fake", "attempts": 1, "first_failed": "2026-01-01"}}})
    )
    before = (ctx.paths.jobs / "retry.json").read_text()
    src = FlakySource(ctx, two_jobs()[:1], fail={"1000": 1})
    go(ctx, src)
    assert src.fetched == ["1000"] and (ctx.paths.jobs / "retry.json").read_text() == before


def test_a_job_whose_places_are_all_abroad_goes_outside_the_us(ctx):
    """#19: the listing said "2 Locations"; the job page listed Toronto and London."""

    class Places(FakeSource):
        def details(self, job):
            lines, info = super().details(job)
            if job["id"] == "1000":
                info["locations"] = [{"name": "Toronto, Canada", "us": False}, {"name": "London, UK", "us": False}]
            if job["id"] == "1001":
                info["locations"] = [{"name": "London, UK", "us": False}, {"name": "Austin, TX", "us": True}]
            return lines, info

    jobs = [dict(j, location="2 Locations") for j in fake_jobs()[:2]]
    go(ctx, Places(ctx, jobs))
    s = state_of(ctx)
    assert "1000" in s["non_us"] and "1000" not in s["matches"]
    assert "1001" in s["matches"]  # one US place is enough
    card = {v["id"]: v for v in page_data(ctx, ctx.today.isoformat())["jobs"]}["1001"]
    assert [p["name"] for p in card["locations"]] == ["London, UK", "Austin, TX"]


def test_failed_pages_are_named_on_the_page_with_what_happened_since(ctx):
    """#4: a structured record per failed job page; the page data says its status."""
    go(ctx, FlakySource(ctx, two_jobs(), fail={"1001": 1}))
    s = state_of(ctx)
    (rec,) = s["runs"][-1]["error_jobs"]
    assert (rec["job_id"], rec["kind"], rec["attempt"]) == ("1001", "retry", 1)
    assert rec["message"] == "connection reset by peer" and rec["text"] in s["runs"][-1]["errors"]
    (item,) = page_data(ctx, ctx.today.isoformat())["error_jobs"]
    assert (item["status"], item["attempt"], item["title"]) == ("retrying", 1, rec["title"])

    go(ctx, FlakySource(ctx, []))  # the next run reads it
    s = state_of(ctx)
    (item,) = page_data(ctx, ctx.today.isoformat())["error_jobs"]
    assert item["status"] == "fixed" and item["by"] == s["runs"][-1]["at"]


def test_a_page_given_up_on_says_so(ctx):
    go(ctx, FlakySource(ctx, two_jobs(), fail={"1001": 99}))
    for _ in range(2):
        go(ctx, FlakySource(ctx, [], fail={"1001": 99}))
    (item,) = page_data(ctx, ctx.today.isoformat())["error_jobs"]
    assert item["status"] == "gave_up"


# ------------------------------------------------- corrupt state files (#79)
@pytest.mark.parametrize("name", ["day", "seen.json"])
def test_a_corrupt_state_file_stops_the_run_and_is_kept(ctx, name):
    go(ctx, FakeSource(ctx, fake_jobs()))
    jobs = ctx.paths.jobs
    path = jobs / (f"{ctx.today.isoformat()}.json" if name == "day" else name)
    broken = path.read_text() + "x"  # one stray byte
    path.write_text(broken)
    src = FakeSource(ctx, fake_jobs())
    with pytest.raises(SystemExit) as e:
        go(ctx, src)
    assert "can't be read" in str(e.value) and "nothing was fetched" in str(e.value)
    assert src.fetched == [] and not path.exists()
    (aside,) = jobs.glob(path.name + ".corrupt-*")
    assert aside.read_text() == broken  # the earlier runs are still there to restore
    go(ctx, FakeSource(ctx, fake_jobs()))  # the lock was released: the next run works


def test_a_corrupt_retry_list_is_moved_aside_and_the_run_goes_on(ctx):
    ctx.paths.jobs.mkdir(parents=True, exist_ok=True)
    (ctx.paths.jobs / "retry.json").write_text("not json{")
    src = FakeSource(ctx, fake_jobs())
    go(ctx, src)
    assert src.fetched and list(ctx.paths.jobs.glob("retry.json.corrupt-*"))


def test_rebuild_reports_a_corrupt_day_and_leaves_it(ctx):
    from rtk_jobwatch.engine import rebuild

    go(ctx, FakeSource(ctx, fake_jobs()))
    path = ctx.paths.jobs / f"{ctx.today.isoformat()}.json"
    path.write_text("{oops")
    with pytest.raises(SystemExit) as e:
        rebuild(ctx, pipeline(ctx, FakeSource(ctx, [])), ctx.today.isoformat(), no_open=True)
    assert "can't rebuild" in str(e.value) and path.read_text() == "{oops"
