"""Card tools on the results page: notes, snooze, prepare application, shortcuts.
Headless Chrome with made-up jobs (see conftest.py)."""

import json

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"


def seed(key, value):
    return f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(value))});"


# ---------------------------------------------------------------- notes
def test_note_add_search_edit_clear(run_page, job):
    got = run_page(
        {
            DAY: [
                job(id="a", title="Staff Engineer"),
                job(id="b", title="Frontend Engineer", company="Globex", score=50),
            ]
        },
        """
        T.key("j"); T.key("n");
        const ta = await T.wait("#main .card.job .noteedit textarea");
        ta.value = "Recruiter called Tuesday";
        T.key("Enter");
        await T.wait(() => T.text("#main .card.job .usernote"));
        const shown = T.text('#main .card.job[data-id="a"] .usernote');
        const stored = T.ls("jobwatch.notes").a.text;
        T.type("#q", "recruiter");
        const found = T.ids();
        T.type("#q", "");
        T.key("j"); T.key("k"); T.key("n");
        const again = await T.wait("#main .card.job .noteedit textarea");
        const prefilled = again.value;
        T.click([...T.$$("#main .noteedit button")].find(b => b.textContent === "Clear"));
        await T.wait(() => !T.$("#main .usernote"));
        return {shown, stored, found, prefilled, after: T.ls("jobwatch.notes")};
        """,
    )
    assert got["shown"] == "✎ Recruiter called Tuesday"
    assert got["stored"] == "Recruiter called Tuesday"
    assert got["found"] == ["a"]  # the search box finds the note's words
    assert got["prefilled"] == "Recruiter called Tuesday"
    assert got["after"] == {}


def test_noted_jobs_appear_in_the_marked_view(run_page, job):
    got = run_page(
        {DAY: [job(id="a"), job(id="b", title="Other")]},
        """
        location.hash = "marked";
        await T.wait(() => T.text("#title") && T.text("#title").startsWith("Marked"));
        await T.wait("#main .card.job");
        return {ids: T.ids(), menu: T.$('#day option[value="marked"]').textContent};
        """,
        before=seed("jobwatch.notes", {"b": {"text": "ask about on-call", "day": DAY, "title": "Other"}}),
    )
    assert got["ids"] == ["b"]
    assert "(1)" in got["menu"]


def test_export_import_round_trip_and_old_exports(run_page, job):
    got = run_page(
        {DAY: [job(id="a"), job(id="b", company="Globex")]},
        """
        const data = JSON.parse(JSON.stringify(exportStored()));
        localStorage.clear();
        MARKS = {}; NOTES = {}; SNOOZE = {}; VIEWS = [];
        const back = importStored(data).map(([st, n]) => [st.label, n]);
        const old = importStored({c: {mark: "interested", day: "2026-01-04"}, junk: {mark: "nope"}}).map(([st, n]) => [st.label, n]);
        return {keys: Object.keys(data).sort(), back, old, notes: T.ls("jobwatch.notes"), snooze: Object.keys(T.ls("jobwatch.snooze")),
                marks: Object.keys(T.ls("jobwatch.marks")).sort(), views: T.ls("jobwatch.views")};
        """,
        before=seed("jobwatch.marks", {"a": {"mark": "skip", "day": DAY}})
        + seed("jobwatch.notes", {"b": {"text": "referral", "day": DAY}})
        + seed("jobwatch.snooze", {"globex": {"name": "Globex", "until": ""}})
        + seed("jobwatch.views", [{"name": "Remote", "qs": "remote=1", "default": True}]),
    )
    assert {"jobwatch.marks", "jobwatch.notes", "jobwatch.snooze", "jobwatch.views", "kind", "version"} <= set(
        got["keys"]
    )
    # alert settings joined the export in #66 (the page data file carries them too)
    assert got["back"] == [["mark", 1], ["note", 1], ["snoozed company", 1], ["saved view", 1], ["alert setting", 1]]
    assert got["views"] == [{"name": "Remote", "qs": "remote=1"}]  # never the default on import
    assert got["old"] == [["mark", 1]]  # a marks-only export from before; bad entries skipped
    assert got["notes"] == {"b": {"text": "referral", "day": DAY}}
    assert got["snooze"] == ["globex"]
    assert got["marks"] == ["a", "c"]


# ---------------------------------------------------------------- snooze
def test_snooze_matches_company_names_and_counts_hidden(run_page, job):
    got = run_page(
        {
            DAY: [
                job(id="a", company="Acme Corp"),
                job(id="b", company="Acme, Inc.", title="Platform Engineer"),
                job(id="c", company="Globex", title="UI Engineer"),
                job(id="d", company="Initech", title="Old snooze"),
            ]
        },
        """
        const hidden = T.ids().sort();
        const note = T.text("#active .snoozetoggle");
        T.click("#active .snoozetoggle");
        const all = T.ids().sort();
        const chip = T.text('#main .card.job[data-id="a"] .snoozechip');
        return {hidden, note, all, chip, stored: Object.keys(T.ls("jobwatch.snooze"))};
        """,
        before=seed(
            "jobwatch.snooze",
            {
                "acme": {"name": "Acme Corp", "until": "2999-01-01"},
                "initech": {"name": "Initech", "until": "2000-01-01"},  # expired
            },
        ),
    )
    assert got["hidden"] == ["c", "d"]  # "Acme, Inc." matches "Acme Corp"; the expired snooze doesn't hide
    assert got["note"] == "2 hidden (snoozed)"
    assert got["all"] == ["a", "b", "c", "d"]
    assert got["chip"] == "💤 Snoozed until 2999-01-01"
    assert got["stored"] == ["acme"]  # expired entries are dropped on load


def test_snooze_from_the_card_and_unsnooze_in_companies(run_page, job):
    got = run_page(
        {DAY: [job(id="a", company="Acme Corp"), job(id="c", company="Globex", title="UI Engineer")]},
        """
        const menu = T.$('#main .card.job[data-id="a"] .snoozemenu');
        menu.open = true;
        T.click([...menu.querySelectorAll(".pop button")].find(b => b.textContent === "Snooze 2 weeks"));
        const after = T.ids();
        const until = T.ls("jobwatch.snooze").acme.until;
        T.click("#opencompanies");
        const row = await T.wait('#cobody tr[data-snoozed="acme"]');
        const listed = row.textContent;
        T.click(row.querySelector("button"));
        await T.wait(() => !T.ls("jobwatch.snooze").acme);
        $("codlg").close();
        return {after, until, listed, back: T.ids().sort()};
        """,
    )
    assert got["after"] == ["c"]
    assert got["until"] > DAY and len(got["until"]) == 10
    assert got["listed"].startswith("Acme Corp")
    assert got["back"] == ["a", "c"]


# ---------------------------------------------------------------- prepare application
def test_prepare_application_copies_fetch_command_path_and_request(run_page, job):
    got = run_page(
        {
            DAY: [
                job(id="a", score=90, apply_url="https://careers.example.com/acme/apply/7"),
                job(id="b", score=50, company="Globex", url="https://boards.example.com/globex/jobs/9"),
            ]
        },
        """
        T.key("j"); T.key("p");
        await T.wait(() => T.clipboard.length === 1);
        T.key("O");
        T.key("j"); T.key("p");
        await T.wait(() => T.clipboard.length === 2);
        T.key("O");
        return {clip: T.clipboard, opened: window.__opened, toast: T.text("#toastmsg"),
                siteButtons: T.$$("#main .card.job .sitebtn").length};
        """,
        before="window.__opened = []; window.open = u => { window.__opened.push(u); return null; };",
    )
    first, second = got["clip"]
    assert first.splitlines()[0].startswith("uv run ats fetch 'https://careers.example.com/acme/apply/7' --company=")
    assert "Saved posting: " in first and first.splitlines()[1].endswith("postings/a.md")
    assert "Tailor my resume for Senior Software Engineer at Acme Corp" in first
    assert second.splitlines()[0].startswith(
        "uv run ats fetch 'https://boards.example.com/globex/jobs/9' --company="
    )  # no company link
    assert got["opened"] == ["https://careers.example.com/acme/apply/7"]
    assert got["toast"] == "No company-site link for this job"
    assert got["siteButtons"] == 1


# ---------------------------------------------------------------- shortcuts
def test_shortcut_list_and_no_shortcuts_while_typing(run_page, job):
    got = run_page(
        {DAY: [job(id="a")]},
        """
        T.key("?");
        const open = $("keysdlg").open, text = T.text("#keysbody");
        $("keysdlg").close();
        T.$("#q").focus(); T.key("j"); T.key("x"); T.key("n");
        const typing = {marks: T.ls("jobwatch.marks"), editors: T.$$(".noteedit").length};
        T.$("#q").blur();
        T.click("#openkeys");
        const button = $("keysdlg").open;
        $("keysdlg").close();
        return {open, text, typing, button, filterKeys: T.$$("#filterkeys kbd").length};
        """,
    )
    assert got["open"] and got["button"]
    for want in ("Prepare application", "Add or edit your note", "Shift+O", "Mark interested"):
        assert want in got["text"]
    assert got["typing"] == {"marks": None, "editors": 0}
    assert got["filterKeys"] >= 14  # the Filters dialog shows the same list


def test_prepare_application_quotes_the_url_for_the_shell(run_page, job):
    """#77: a feed's URL can't run anything when the copied command is pasted."""
    import shlex

    evil = "https://careers.example.com/apply?a=1&b=2;rm -rf x$(touch y)'z"
    got = run_page(
        {
            DAY: [
                job(id="a", apply_url=evil, title=evil),
                job(id="b", title="Other", url="javascript:alert(1)", score=10),
            ]
        },
        """
        return {one: fetchCommand(JOBS.get("a")), two: fetchCommand(JOBS.get("b"))};
        """,
    )
    words = shlex.split(got["one"])
    assert words[:5] == ["uv", "run", "ats", "fetch", evil]  # one argument, nothing else
    assert f"--title={evil}" in words and all(w.startswith("--") for w in words[5:])  # the rest is quoted too
    assert got["two"] == "No https link to fetch for this job."
