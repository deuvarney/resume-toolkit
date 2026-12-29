"""The public demo layer (demo/): the banner and tour, the run picker, and the simulated Prepare.
The scripts are evaluated on the real results page after it renders, the way the demo site's extra
<script> tags run them. Every job and the user are made up (Acme, Jane Doe)."""

import json
import re
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parents[3] / "demo"
DEMO_JS = (DEMO_DIR / "demo.js").read_text()
DEMO_PREPARE = (DEMO_DIR / "demo-prepare.js").read_text()
DEMO_BOOT = (DEMO_DIR / "demo-boot.js").read_text()
DEMO_FILES = (DEMO_DIR / "demo-files.js").read_text()
DEMO_CSS = (DEMO_DIR / "demo.css").read_text()
D, D0 = "2026-01-05", "2026-01-04"
LOAD = f"(0, eval)({json.dumps(DEMO_JS)});"
LOAD_ALL = LOAD + f"(0, eval)({json.dumps(DEMO_PREPARE)});"
FAST = "window.JOBWATCH_DEMO = {tickMs: 120, stepMs: 20};"
HOSTILE = '<img src=x onerror="window.__pwned=1">'

PERSONA = {
    "name": "Jane Doe",
    "role": "Senior Software Engineer",
    "contact": "(555) 010-0199 | jane.doe@example.com | https://www.linkedin.com/in/example",
    "summary": "Senior software engineer with 9+ years building web products. Led a reporting rebuild used by "
    "400 customers. Comfortable owning a service from design doc to on-call.",
    "roles": [
        {
            "head": "Acme Analytics | Remote - Senior Software Engineer",
            "dates": "MARCH 2022 - CURRENT",
            "bullets": [
                "Mentored three engineers through their first launches.",
                "Designed an event-driven import pipeline on AWS Lambda and SQS.",
                "Led the rebuild of the reporting app in React and TypeScript.",
            ],
        },
        {
            "head": "Globex Software | Remote - Software Engineer",
            "dates": "JUNE 2018 - FEBRUARY 2022",
            "bullets": ["Partnered with design on the settings flow.", "Built a shared React component library."],
        },
    ],
    "skills": [
        {"category": "Frontend", "items": ["HTML", "CSS", "React", "TypeScript"]},
        {"category": "Cloud & Infrastructure", "items": ["Docker", "AWS (Lambda, SQS, S3)", "CI/CD"]},
    ],
    "education": ["Example State University - BS Computer Science"],
    "stories": [
        "Mentored three engineers through their first production launches.",
        "Led the rebuild of the reporting app, cutting page load from 6 seconds to under 2 in React.",
        "Replaced nightly batch imports with an event-driven AWS pipeline, so data lands within minutes.",
        "Owned the export service from design doc through on-call, bringing failed exports from 3% to under 0.5%.",
        "Built a shared React component library adopted by three product teams.",
    ],
}
PERSONA_FILE = {"data/persona.js": "window.DEMO_PERSONA = " + json.dumps(PERSONA) + ";\n"}


def test_prepare_builds_tabs_with_a_tailored_resume_and_a_cover_letter(run_page, job):
    got = run_page(
        {
            D: [
                job(
                    id="a",
                    title=f"Staff Engineer {HOSTILE}",
                    company="Acme Corp",
                    score=81,
                    skills=["React", "TypeScript", "AWS", "Elixir"],
                    my_skills=["React", "TypeScript", "AWS"],
                    lacking_skills=["Elixir"],
                    score_why=["+30 your stack in the posting"],
                    salary="$150K-$180K",
                )
            ]
        },
        FAST
        + LOAD_ALL
        + """
        T.click(T.$('#main .card.job .prepbtn'));
        const dlg = await T.wait('#demo-prep[open]');
        const staged = dlg.querySelector('[role=status]').textContent;
        await T.wait(() => dlg.querySelector('[role=tablist]'), 8000);
        const tabs = [...dlg.querySelectorAll('[role=tab]')].map(t => t.textContent);
        const out = {staged, tabs, selected: dlg.querySelector('[role=tab][aria-selected=true]').textContent,
                     fit: dlg.querySelector('[role=tabpanel]').textContent};
        const pick = async name => { T.click([...dlg.querySelectorAll('[role=tab]')].find(t => t.textContent === name));
                                     await T.sleep(30); return dlg.querySelector('[role=tabpanel]'); };
        let p = await pick('Questions');
        out.questions = [...p.querySelectorAll('.dp-q')].map(q => q.textContent);
        p = await pick('Resume');
        out.resume = p.textContent;
        out.skillsFirst = [...p.querySelectorAll('.dp-skills li')].map(li => li.textContent);
        out.marked = [...p.querySelectorAll('mark')].map(m => m.textContent);
        out.moved = p.querySelectorAll('.dp-up').length;
        out.firstBullets = [...p.querySelectorAll('.dp-role')][0].textContent;
        out.checks = [...p.querySelectorAll('.dp-checks li')].map(li => li.className + ':' + li.textContent);
        p = await pick('Cover letter');
        out.letter = p.textContent;
        out.words = +/Length: (\\d+) words/.exec(p.textContent)[1];
        out.imgs = dlg.querySelectorAll('img').length; out.pwned = window.__pwned || 0;
        T.click(dlg.querySelector('.dlg-foot .btn.primary'));
        out.closed = !dlg.open;
        return out;
        """,
        files=PERSONA_FILE,
        hash=D,
        timeout=120,
    )
    assert got["staged"].startswith("Fetching the application form")
    assert got["tabs"] == ["Fit", "Questions", "Resume", "Cover letter"] and got["selected"] == "Fit"
    assert "score 81" in got["fit"] and "+30 your stack in the posting" in got["fit"] and "Elixir" in got["fit"]
    # questions: answers from the answer bank, a drafted one, the pay rule, and the one never filled
    q = " ".join(got["questions"])
    assert "authorized to work" in q and "Never filled" in q and "Posted range: $150K-$180K" in q
    assert "Drafted: pick one" in q and "linkedin.com/in/example" in q
    # resume: matched skills first and highlighted, the missing skill left out and said so, bullets reordered
    assert got["skillsFirst"][0].startswith("Frontend: React | TypeScript")
    assert got["skillsFirst"][1].startswith("Cloud & Infrastructure: AWS (Lambda, SQS, S3)")
    assert set(got["marked"]) >= {"React", "TypeScript", "AWS (Lambda, SQS, S3)"}
    assert "Not added: Elixir" in got["resume"] and "Elixir" not in got["firstBullets"]
    assert got["moved"] >= 1 and got["firstBullets"].index("Led the rebuild") < got["firstBullets"].index("Mentored")
    assert any(c.startswith("ok:One page:") for c in got["checks"])
    assert (
        "Staff Engineer" in got["resume"] and "Senior Software Engineer" in got["resume"]
    )  # header title kept: too long
    # cover letter: the template's structure, three stories with results, a length that meets the target
    assert "I am excited to apply for the" in got["letter"] and "Hiring Manager" in got["letter"]
    assert "Sincerely," in got["letter"] and "Jane Doe" in got["letter"] and "Elixir" not in got["letter"]
    assert 280 <= got["words"] <= 340
    # board text is only ever shown as text
    assert HOSTILE in got["letter"] and got["imgs"] == 0 and got["pwned"] == 0
    assert got["closed"]


def test_prepare_tip_says_it_is_simulated(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        LOAD_ALL
        + """
        const btn = T.$('#main .card.job .prepbtn');
        btn.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}));
        await T.wait('#tip.show');
        return T.text('#tip');
        """,
        hash=D,
    )
    assert "Simulated in the demo" in got and "Copies the ats fetch command" not in got


def test_without_the_demo_layer_prepare_still_copies(run_page, job):
    got = run_page(
        {D: [job(id="a", url="https://example.com/jobs/1")]},
        """
        T.click(T.$('#main .card.job .prepbtn'));
        await T.wait(() => T.clipboard.length);
        return {text: T.clipboard[0], dialog: !!T.$('#demo-prep')};
        """,
        hash=D,
    )
    assert "uv run ats fetch 'https://example.com/jobs/1'" in got["text"] and not got["dialog"]


def test_banner_details_open_and_say_what_is_simulated(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        LOAD
        + """
        const more = T.$('#demo-banner .demo-more'), box = T.$('#demo-detail');
        const before = {hidden: box.hidden, expanded: more.getAttribute('aria-expanded')};
        T.click(more);
        return {before, hidden: box.hidden, expanded: more.getAttribute('aria-expanded'), text: box.textContent};
        """,
        hash=D,
    )
    assert got["before"] == {"hidden": True, "expanded": "false"}
    assert got["hidden"] is False and got["expanded"] == "true"
    assert "Simulated: Run job watcher" in got["text"] and "and Prepare" in got["text"]
    assert "Sample days:" in got["text"]
    assert "Files: connecting a folder or file works on a made-up home folder" in got["text"]


def test_demo_never_shows_the_visitors_own_marks_or_file_access(run_page, job):
    """Chrome shares localStorage and IndexedDB between file:// pages: the demo must not read the
    marks, notes and connected files of the visitor's real results page."""
    seed = (
        "localStorage.setItem('jobwatch.marks', JSON.stringify({a: {mark: 'skip', day: 'x', title: 't', company: 'c', at: 'x'}}));"
        "localStorage.setItem('jobwatch.notes', JSON.stringify({a: 'my private note'}));"
    )
    page = run_page(
        {D: [job(id="a", title="Staff Engineer")]},
        """
        const c = T.$('#main .card.job');
        return {skipped: c.classList.contains('mark-skip'), note: c.dataset.text.includes('private'),
                picker: typeof window.showOpenFilePicker, dir: typeof window.showDirectoryPicker};
        """,
        before=seed + DEMO_BOOT,
        hash=D,
    )
    assert page == {"skipped": False, "note": False, "picker": "undefined", "dir": "undefined"}
    control = run_page(
        {D: [job(id="a", title="Staff Engineer")]},
        "return T.$('#main .card.job').classList.contains('mark-skip');",
        before=seed,
        hash=D,
    )
    assert control is True  # without the boot script the same seeded marks do show (the leak this prevents)


def runs_file(job, *kinds):
    """data/runs.js for the page: (key, label, {day: titles}) per run type, each with its own results."""

    def data(day, titles):
        jobs = [job(id=f"{day}-{t}-{i}", title=t) for i, t in enumerate(titles)]
        return {
            "day": day,
            "jobs": jobs,
            "runs": [{"at": "09:00", "new": len(jobs)}],
            "errors": [],
            "error_jobs": [],
            "live": None,
        }

    runs = {
        k: {"label": label, "blurb": f"About {label}.", "days": {d: data(d, titles) for d, titles in days.items()}}
        for k, label, days in kinds
    }
    return "window.DEMO_RUNS = " + json.dumps({"order": [k for k, _, _ in kinds], "runs": runs}) + ";\n"


def two_runs(job):
    return {
        "data/runs.js": runs_file(
            job,
            ("all", "All boards", {D0: ["Zeta Engineer"], D: ["Alpha Engineer", "Beta Engineer"]}),
            (
                "fin",
                "Fintech, strict stack",
                {D0: ["Eta Engineer"], D: ["Gamma Engineer", "Delta Engineer", "Epsilon Engineer"]},
            ),
        )
    }


def two_days(job):
    return {
        D0: [job(id="z", title="Zeta Engineer")],
        D: [job(id="x", title="Alpha Engineer"), job(id="y", title="Beta Engineer")],
    }


def test_switching_run_type_shows_that_runs_results_on_every_day(run_page, job):
    got = run_page(
        two_days(job),
        LOAD
        + """
        await T.wait('#demo-runbar input[value=fin]');
        const radios = T.$$('#demo-runbar input').map(i => i.value);
        const blurb0 = T.text('.demo-run-blurb'), status0 = T.text('.demo-run-status');
        const titles = () => T.texts('#main .card.job h3').sort();
        const all = titles(), head0 = T.text('h2[data-section=match]');
        T.click(T.$('#demo-runbar input[value=fin]'));
        await T.wait(() => titles().includes('Gamma Engineer'));
        const head1 = T.text('h2[data-section=match]');
        const fin = titles(), blurb1 = T.text('.demo-run-blurb'), status1 = T.text('.demo-run-status');
        location.hash = '#' + JOBWATCH.days[0];   // another day: also this run type's
        await T.wait(() => titles().includes('Eta Engineer'));
        const other = titles();
        T.click(T.$('#demo-runbar input[value=all]'));
        await T.wait(() => titles().includes('Zeta Engineer'));
        return {head0, head1, radios, blurb0, status0, all, fin, blurb1, status1, other, back: titles()};
        """,
        files=two_runs(job),
        hash=D,
        timeout=120,
    )
    assert got["radios"] == ["all", "fin"] and got["blurb0"] == "Not a profile: About All boards."
    assert got["head0"] == "All matches (2)" and got["head1"] == "Fintech, strict stack matches (3)"
    assert got["all"] == ["Alpha Engineer", "Beta Engineer"]
    assert got["fin"] == ["Delta Engineer", "Epsilon Engineer", "Gamma Engineer"]
    assert got["blurb1"] == "Profile fin: About Fintech, strict stack."
    assert got["status1"].startswith("Showing: Fintech, strict stack (saved results)")
    assert got["other"] == ["Eta Engineer"] and got["back"] == ["Zeta Engineer"]


def test_run_picker_replays_a_run_through_the_live_banner(run_page, job):
    got = run_page(
        two_days(job),
        FAST
        + LOAD
        + """
        await T.wait('#demo-runbar input[value=fin]');
        T.click(T.$('#demo-runbar input[value=fin]'));
        await T.wait(() => T.texts('#main .card.job h3').includes('Gamma Engineer'));
        T.click(T.$('#demo-run-go'));
        const disabled = T.$('#demo-run-go').disabled;
        await T.wait(() => /Run in progress/.test(T.text('#livetext') || ''), 6000);
        const during = T.text('#livetext');
        await T.wait(() => /Run finished/.test(T.text('#livetext') || ''), 15000);
        const titles = T.texts('#main .card.job h3');
        return {disabled, during, after: T.text('#livetext'), titles,
                status: T.text('.demo-run-status'), enabled: !T.$('#demo-run-go').disabled};
        """,
        files=two_runs(job),
        hash=D,
        timeout=120,
    )
    assert got["disabled"] is True and got["enabled"] is True
    assert "Run in progress" in got["during"] and "Run finished" in got["after"]
    assert sorted(got["titles"]) == ["Delta Engineer", "Epsilon Engineer", "Gamma Engineer"]  # the picked run's results
    assert got["status"].startswith("Finished: Fintech, strict stack. 3 job pages checked")


def test_run_picker_and_banner_wait_for_the_page_to_list_its_days(run_page, job):
    """demo.js is deferred but the page loads data/index.js itself: it can run first."""
    got = run_page(
        {D: [job(id="x", title="Alpha Engineer")]},
        """
        const days = JOBWATCH.days; delete JOBWATCH.days;
        setTimeout(() => { JOBWATCH.days = days; }, 300);
        """
        + LOAD
        + """
        await T.wait('#demo-runbar input[value=all]');
        return {note: T.text('#demo-detail'), run: !!T.$('#demo-run-go')};
        """,
        files={"data/runs.js": runs_file(job, ("all", "All boards", {D: ["Alpha Engineer"]}))},
        hash=D,
    )
    assert got["run"] and f"collected {D}" in got["note"]


def test_the_tour_walks_the_page_and_closes(run_page, job):
    got = run_page(
        two_days(job),
        LOAD
        + """
        await T.wait('#demo-runbar input[value=all]');
        T.click(T.$('#demo-tour-go'));
        const card = await T.wait('#demo-tour-card');
        const first = {title: card.querySelector('h2').textContent, count: card.querySelector('.demo-tour-count').textContent,
                       back: [...card.querySelectorAll('button')].find(b => b.textContent === 'Back').disabled};
        const next = () => T.click([...card.querySelectorAll('button')].find(b => /^(Next|Done)$/.test(b.textContent)));
        const titles = [first.title];
        for (let i = 0; i < 20 && T.$('#demo-tour-card'); i++) {
          const label = [...card.querySelectorAll('button')].find(b => /^(Next|Done)$/.test(b.textContent)).textContent;
          if (label === 'Done') break;
          next(); titles.push(card.querySelector('h2').textContent);
        }
        const last = [...card.querySelectorAll('button')].find(b => /^(Next|Done)$/.test(b.textContent)).textContent;
        const spot = T.$('#demo-tour-spot').getBoundingClientRect().width > 0;
        document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true, cancelable: true}));
        return {first, titles, last, spot, closed: !T.$('#demo-tour-card') && !T.$('#demo-tour-spot'),
                focus: document.activeElement.id};
        """,
        files=two_runs(job),
        hash=D,
        timeout=120,
    )
    assert got["first"]["title"] == "Profile picker" and got["first"]["back"] is True
    assert re.fullmatch(r"Step 1 of \d+", got["first"]["count"])
    assert got["titles"][:3] == ["Profile picker", "Pages", "Days"] and got["titles"][-1] == "Profiles"
    assert "Filters" in got["titles"] and "The score" in got["titles"]
    assert got["last"] == "Done" and got["spot"] and got["closed"] and got["focus"] == "demo-tour-go"


BOOT_OLD = DEMO_BOOT.replace('var ANCHOR = "";', 'var ANCHOR = "2026-01-05";')  # as built on 5 January


def test_dates_move_forward_so_an_old_build_looks_fresh(run_page):
    got = run_page(
        {D: [], "2026-01-04": []},
        """
        const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
        const now = new Date(), today = iso(now);
        const back = n => iso(new Date(now.getFullYear(), now.getMonth(), now.getDate() - n));
        JOBWATCH.days = ['2026-01-04', '2026-01-05'];
        JOBWATCH['2026-01-05'] = {day: '2026-01-05', jobs: [{id: 'a', posted_at: '2026-01-03T10:00:00', found_at: '2026-01-05T09:10:00', salary: '$1K'}],
                                  note: 'built 2026-01-05 stays text'};
        DEMO_RUNS = {order: ['all'], runs: {all: {days: {'2026-01-05': {day: '2026-01-05'}}}}};
        const s = document.createElement('script'); s.src = 'data/' + today + '.js?t=1';
        JOBWATCH_DEMO.setDay('2026-01-05', {raw: '2026-01-05'});
        return {days: JOBWATCH.days, want: [back(1), today], keys: Object.keys(JOBWATCH).sort(),
                job: JOBWATCH[today] && JOBWATCH[today].jobs && JOBWATCH[today].jobs[0], day: JOBWATCH[today] && JOBWATCH[today].day,
                runs: Object.keys(DEMO_RUNS.runs.all.days), today, twoDaysAgo: back(2), oneDayAgo: back(1),
                src: s.getAttribute('src'), raw: JOBWATCH['2026-01-05'], note: JOBWATCH[today] && JOBWATCH[today].note,
                offset: JOBWATCH_DEMO.dateOffset};
        """,
        before=BOOT_OLD,
        ready="body",
    )
    assert got["offset"] > 0 and got["days"] == got["want"]
    assert (
        got["job"]["posted_at"] == got["twoDaysAgo"] + "T10:00:00"
        and got["job"]["found_at"] == got["today"] + "T09:10:00"
    )
    assert got["day"] == got["today"] and got["runs"] == [got["today"]] and got["job"]["salary"] == "$1K"
    assert got["note"] == "built 2026-01-05 stays text"  # only whole date values move, never text that mentions one
    assert got["src"] == "data/2026-01-05.js?t=1"  # the page asks for the moved day; the file is named by the build day
    assert got["raw"] == {"raw": "2026-01-05"}  # the demo's own writes are not moved again


def test_a_build_from_long_ago_still_renders_with_todays_dates(run_page, job):
    got = run_page(
        {
            "2026-01-04": [
                job(id="z", title="Zeta Engineer", posted_at="2026-01-04T08:00:00", found_at="2026-01-04T09:00:00")
            ],
            D: [job(id="x", title="Alpha Engineer", posted_at="2026-01-05T08:00:00", found_at="2026-01-05T09:00:00")],
        },
        """
        const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
        return {titles: T.texts('#main .card.job h3'), days: JOBWATCH.days, today: iso(new Date())};
        """,
        before=BOOT_OLD,
    )
    assert got["titles"] == ["Alpha Engineer"] and got["days"][-1] == got["today"]  # the latest day is today


DOC_JOB = {
    "title": "Staff Engineer", "company": "Acme Corp", "skills": ["React", "TypeScript", "AWS", "Elixir"],
    "my_skills": ["React", "TypeScript", "AWS"], "lacking_skills": ["Elixir"], "salary": "$150K-$180K",
}  # fmt: skip


def test_documents_are_written_in_the_toolkits_own_formats(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        LOAD_ALL
        + f"""
        const p = {json.dumps(PERSONA)};
        const docs = JOBWATCH_DEMO.buildDocuments({json.dumps(DOC_JOB)}, p);
        return docs;
        """,
        hash=D,
    )
    resume, letter = got["resume"], got["letter"]
    assert got["resumeName"] == "Resume_Acme-Corp.txt" and got["letterName"] == "CoverLetter_Acme-Corp.txt"
    lines = resume.splitlines()
    assert lines[0] == "Jane Doe | Staff Engineer" and lines[1].startswith("(555)")  # header: the posting's title fits
    assert [x for x in lines if x in ("SUMMARY", "EXPERIENCE", "SKILLS", "EDUCATION")] == [
        "SUMMARY",
        "EXPERIENCE",
        "SKILLS",
        "EDUCATION",
    ]
    assert "MARCH 2022 - CURRENT" in lines and any(x.startswith("➢ Led the rebuild") for x in lines)
    assert "➢ Frontend: React | TypeScript | HTML | CSS" in lines and "Elixir" not in resume
    assert "↑" not in resume and "<mark>" not in resume  # the preview's markers are not in the file
    assert letter.splitlines()[:2] == ["Jane Doe", PERSONA["contact"]]
    assert (
        "Hiring Manager\nAcme Corp\n" in letter
        and "I am excited to apply for the Staff Engineer role at Acme Corp." in letter
    )
    assert letter.count("\n* ") == 3 and letter.rstrip().endswith("Sincerely,\nJane Doe")


def test_documents_can_be_downloaded_or_saved_as_pdf(run_page, job):
    got = run_page(
        {D: [job(id="a", title="Staff Engineer", company="Acme Corp", skills=["React"], my_skills=["React"])]},
        FAST
        + LOAD_ALL
        + """
        const saved = [];
        URL.createObjectURL = blob => { saved.push({blob}); return 'blob:demo'; };
        HTMLAnchorElement.prototype.click = function () { if (this.download) saved.at(-1).name = this.download; };
        const printed = [];
        window.open = () => ({focus() {}, print() { printed.push('print'); }, document: {open() {}, write(h) { printed.push(h); }, close() {}, set title(v) { printed.push('title:' + v); }}});
        T.click(T.$('#main .card.job .prepbtn'));
        const dlg = await T.wait('#demo-prep[open]');
        await T.wait(() => dlg.querySelector('[role=tablist]'), 8000);
        const tab = async name => { T.click([...dlg.querySelectorAll('[role=tab]')].find(t => t.textContent === name)); await T.sleep(30); };
        const btn = label => [...dlg.querySelectorAll('.dp-actions .btn')].find(b => b.textContent === label);
        await tab('Resume');
        T.click(btn('Download .txt'));
        const note = dlg.querySelector('.dp-side [role=status]').textContent;
        T.click(btn('Save as PDF'));
        await T.sleep(400);
        await tab('Cover letter');
        T.click(btn('Download .txt'));
        await T.sleep(400);
        const files = [];
        for (const s of saved) files.push({name: s.name, text: await s.blob.text()});
        return {files, note, printed, both: !!dlg.querySelector('#dp-both'), tourClass: dlg.querySelector('#dp-tour').className, bannerClass: T.$('#demo-tour-go').className};
        """,
        files=PERSONA_FILE,
        hash=D,
        timeout=120,
    )
    names = [f["name"] for f in got["files"]]
    assert names == ["Resume_Acme-Corp.txt", "CoverLetter_Acme-Corp.txt"]  # one download per click; no "both" button
    assert (
        got["both"] is False and got["tourClass"] == got["bannerClass"] == "demo-tour"
    )  # same look as the banner's tour button
    assert got["files"][0]["text"].startswith("Jane Doe | Staff Engineer\n") and "SUMMARY" in got["files"][0]["text"]
    assert got["files"][1]["text"].startswith("Jane Doe\n(555)") and "Sincerely," in got["files"][1]["text"]
    assert got["note"].startswith("Downloaded Resume_Acme-Corp.txt")
    html = " ".join(got["printed"])
    assert (
        "dp-paper" in html and "Jane Doe" in html and "title:Resume_Acme-Corp" in html and got["printed"][-1] == "print"
    )
    assert "@page" in html and ".dp-up{display:none}" in html  # the PDF drops the preview's markers


def test_the_prepare_dialog_has_its_own_tour(run_page, job):
    got = run_page(
        {
            D: [
                job(
                    id="a",
                    title="Staff Engineer",
                    my_skills=["React"],
                    lacking_skills=["Elixir"],
                    skills=["React", "Elixir"],
                )
            ]
        },
        FAST
        + LOAD_ALL
        + """
        T.click(T.$('#main .card.job .prepbtn'));
        const dlg = await T.wait('#demo-prep[open]');
        await T.wait(() => dlg.querySelector('#dp-tour'), 8000);
        T.click(dlg.querySelector('#dp-tour'));
        const card = await T.wait('#demo-prep #demo-tour-card');
        const seen = [], tabs = [];
        for (let i = 0; i < 20; i++) {
          seen.push(card.querySelector('h2').textContent);
          tabs.push(dlg.querySelector('[role=tab][aria-selected=true]').textContent);
          const b = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (b.textContent === 'Done') break;
          b.click();
        }
        const inDialog = !!dlg.querySelector('#demo-tour-card');
        document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true, cancelable: true}));
        await T.sleep(50);
        return {seen, tabs, inDialog, tourGone: !T.$('#demo-tour-card'), dialogOpen: dlg.open};
        """,
        files=PERSONA_FILE,
        hash=D,
        timeout=120,
    )
    assert got["seen"] == [
        "Four documents",
        "Fit",
        "Questions",
        "The resume",
        "Never untrue",
        "Checks",
        "The cover letter",
        "Download",
    ]
    assert got["tabs"] == ["Fit", "Fit", "Questions", "Resume", "Resume", "Resume", "Cover letter", "Cover letter"]
    assert got["inDialog"] and got["tourGone"] and got["dialogOpen"]  # Escape ends the tour, not the dialog


def test_the_applications_page_has_its_own_tour(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        LOAD
        + """
        T.click(T.$('#tab-apps'));
        await T.wait('#apps-summary');
        T.click(T.$('#demo-tour-go'));
        const card = await T.wait('#demo-tour-card');
        const seen = [];
        for (let i = 0; i < 12; i++) {
          seen.push(card.querySelector('h2').textContent);
          const b = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (b.textContent === 'Done') break;
          b.click();
        }
        return seen;
        """,
        hash=D,
        timeout=120,
    )
    assert got[:3] == ["Your applications", "Find and filter", "The table"] and got[-1] == "Back to the jobs"


VFS_SEED = {
    "toolkit.toml": "config_version = 1\n",
    "reference/applications.csv": "company,role,salary,applied,updated,status,url\nAcme,Engineer,,2026-01-02,,Pending,\n",
    "reference/company-ratings.csv": "company,source,rating,reviews,checked,url,notes\n",
}
VFS_FILE = {"data/vfs.js": "window.DEMO_VFS = " + json.dumps(VFS_SEED) + ";\n"}
VFS_BEFORE = DEMO_BOOT + DEMO_FILES


def test_the_pretend_disk_behaves_like_the_file_api(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        """
        const root = await showDirectoryPicker({id: 'rtk-home', mode: 'readwrite'});
        const out = {rootName: root.name, rootKind: root.kind, virtual: showDirectoryPicker.demoVirtual === true};
        out.perm = [await root.queryPermission({mode: 'readwrite'}), await root.requestPermission({mode: 'readwrite'})];
        out.config = await readText(await root.getFileHandle('toolkit.toml'));       // the seeded settings
        const missing = async f => { try { await f(); return 'found'; } catch (e) { return e.name; } };
        out.missingFile = await missing(() => root.getFileHandle('nope.txt'));
        out.missingDir = await missing(() => root.getDirectoryHandle('nope'));
        const ref = await root.getDirectoryHandle('reference');
        const log = await ref.getFileHandle('applications.csv');
        out.file = {name: log.name, kind: log.kind, size: (await log.getFile()).size};
        await writeText(log, 'changed\\n');                                          // the pages' own writer
        out.after = await readText(log);
        const made = await (await root.getDirectoryHandle('reference/layoffs'.split('/')[0])).getDirectoryHandle('layoffs', {create: true});
        await writeText(await made.getFileHandle('manual.csv', {create: true}), 'x,y\\n');
        const names = [];
        for await (const [name, h] of ref.entries()) names.push(name + ':' + h.kind);
        out.entries = names.sort();
        const rootNames = [];
        for await (const [name] of root.entries()) rootNames.push(name);
        out.rootNames = rootNames.sort();
        const [opened] = await showOpenFilePicker({id: 'rtk-config', multiple: false});
        out.opened = opened.name;
        const saved = await showSaveFilePicker({id: 'rtk-pagedata', suggestedName: 'marks.json'});
        out.saved = [saved.name, await readText(saved)];
        const rating = (await showOpenFilePicker({id: 'rtk-rating'}))[0];
        out.rating = await readText(rating);
        const w = await log.createWritable({keepExistingData: true});
        await w.write('more\\n'); await w.close();
        out.appended = await readText(log);
        out.persisted = JOBWATCH_DEMO.files.read('reference/applications.csv');
        return out;
        """,
        before=VFS_BEFORE,
        files=VFS_FILE,
        hash=D,
        timeout=120,
    )
    assert got["rootName"] == "demo-home" and got["rootKind"] == "directory" and got["virtual"] is True
    assert got["perm"] == ["granted", "granted"] and got["config"] == "config_version = 1\n"
    assert got["missingFile"] == "NotFoundError" and got["missingDir"] == "NotFoundError"
    assert got["file"]["name"] == "applications.csv" and got["file"]["kind"] == "file" and got["file"]["size"] > 20
    assert got["after"] == "changed\n" and got["appended"] == "changed\nmore\n" and got["persisted"] == got["appended"]
    assert got["entries"] == ["applications.csv:file", "company-ratings.csv:file", "layoffs:directory"]
    assert got["rootNames"] == ["reference", "toolkit.toml"]
    assert got["opened"] == "toolkit.toml" and got["saved"] == ["marks.json", ""]
    assert got["rating"].startswith("company,source,rating")


def test_a_pretend_handle_is_stored_as_a_reference_and_comes_back_usable(run_page, job):
    """The pages keep their handles in IndexedDB, which can only store plain data: a pretend handle goes in as a
    small reference (strip) and comes back as a working handle (revive). The hooks on IDBObjectStore.put and
    IDBRequest.result apply exactly these two."""
    got = run_page(
        {D: [job(id="a")]},
        """
        const root = await showDirectoryPicker();
        const file = (await showOpenFilePicker({id: 'rtk-applications'}))[0];
        const rawClones = (() => { try { structuredClone(file); return true; } catch (e) { return false; } })();
        const refs = [JOBWATCH_DEMO.files.strip(root), JOBWATCH_DEMO.files.strip(file)];
        const cloned = structuredClone(refs);                       // what IndexedDB does: fine for a reference
        const [home, log] = JOBWATCH_DEMO.files.revive(cloned);
        const plain = JOBWATCH_DEMO.files.strip({a: 1});
        return {rawClones, refs, home: home.kind + ':' + home.name, name: log.name, perm: await log.queryPermission(),
                text: await readText(log), viaHome: await readText(await (await home.getDirectoryHandle('reference')).getFileHandle('applications.csv')),
                plain, list: JOBWATCH_DEMO.files.revive([{__vfsRef: 'file', path: 'toolkit.toml'}, 5]).length};
        """,
        before=VFS_BEFORE,
        files=VFS_FILE,
        hash=D,
        timeout=120,
    )
    assert got["rawClones"] is False  # a pretend handle can't be stored as it is: that is why it goes in as a reference
    assert got["refs"] == [
        {"__vfsRef": "dir", "path": "", "name": "demo-home"},
        {"__vfsRef": "file", "path": "reference/applications.csv"},
    ]
    assert got["home"] == "directory:demo-home" and got["name"] == "applications.csv" and got["perm"] == "granted"
    assert got["text"] == got["viaHome"] == VFS_SEED["reference/applications.csv"]
    assert got["plain"] == {"a": 1} and got["list"] == 2  # anything else passes through untouched


def test_files_page_connects_the_pretend_folder_and_writes_to_it(run_page, job):
    got = run_page(
        {D: [job(id="a", title="Staff Engineer", company="Acme Corp")]},
        LOAD
        + f"const style = document.createElement('style'); style.textContent = {json.dumps(DEMO_CSS)}; document.head.append(style);"
        + """
        const runbarShown = () => getComputedStyle(T.$('#demo-runbar')).display !== 'none';
        await T.wait('#demo-runbar input[value=all]');
        const before = runbarShown();
        T.click('#tab-files');
        const connect = await T.wait(() => [...document.querySelectorAll('button')].find(b => /Connect folder/.test(b.textContent)));
        const hidden = !runbarShown();
        T.click(connect);
        await T.wait(() => /Connected/.test(T.text('.ftable') || ''), 8000);
        const rows = T.$$('.ftable tbody tr').map(r => r.textContent.replace(/\\s+/g, ' ').trim().slice(0, 90));
        const home = T.text('#filesbody');
        // the real write path: add an application row and read it back from the pretend disk
        await changeFile('applications', text => text + 'Acme Corp,Staff Engineer,,2026-01-05,,Pending,\\n');
        return {before, hidden, rows, home: home.slice(0, 200), disk: JOBWATCH_DEMO.files.read('reference/applications.csv'),
                backups: (BACKUPS.applications || []).length};
        """,
        before=VFS_BEFORE,
        files={**VFS_FILE, **two_runs(job)},
        hash=D,
        timeout=120,
    )
    assert got["before"] is True and got["hidden"] is True  # the run types belong to the Jobs view
    assert any(r.startswith("Application log") and "Connected" in r for r in got["rows"])
    assert any(r.startswith("Your settings (toolkit.toml)") and "Connected" in r for r in got["rows"])
    assert "demo-home" in got["home"]
    assert got["disk"].endswith("Acme Corp,Staff Engineer,,2026-01-05,,Pending,\n") and got["disk"].startswith(
        "company,role"
    )
    assert got["backups"] == 1  # the page backed the file up before changing it


def test_the_demo_opens_in_the_light_theme_once(run_page, job):
    fresh = run_page(
        {D: [job(id="a")]},
        "return {theme: localStorage.getItem('rtk.theme'), attr: document.documentElement.getAttribute('data-theme')};",
        before=DEMO_BOOT,
        hash=D,
    )
    assert fresh == {"theme": "light", "attr": "light"}
    chose_system = run_page(  # the default was already applied once and the visitor picked System: that stays
        {D: [job(id="a")]},
        "return {theme: localStorage.getItem('rtk.theme'), attr: document.documentElement.getAttribute('data-theme')};",
        before="localStorage.setItem('rtk-demo:theme-default', '1');" + DEMO_BOOT,
        hash=D,
    )
    assert chose_system == {"theme": None, "attr": None}
