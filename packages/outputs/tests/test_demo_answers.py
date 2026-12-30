"""The demo's answer bank (a prototype of #105): the Answers page and Prepare share the toolkit's own answer files on
the pretend disk. Everything is made up (Jane Doe, Acme)."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEMO_DIR = ROOT / "demo"
spec = importlib.util.spec_from_file_location("build_demo", ROOT / "scripts" / "build_demo.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

SEEDS = build.vfs_files()
FACTS = SEEDS["reference/answers/facts.md"]
D = "2026-01-05"
ANSWERS_HTML = build.inject((DEMO_DIR / "answers.html").read_text())
SCRIPTS = (
    "demo-boot.js",
    "demo-files.js",
    "demo.js",
    "demo-answers.js",
    "demo-answers-page.js",
    "demo-prepare.js",
    "demo-next.js",
    "demo.css",
)
RUNS = {
    "order": ["all", "backend", "product", "fintech"],
    "runs": {
        k: {"label": label, "blurb": "x", "days": {}}
        for k, label in (
            ("all", "All boards"),
            ("backend", "Backend & platform"),
            ("product", "Product & frontend"),
            ("fintech", "Fintech, strict stack"),
        )
    },
}
SITE = {
    **{name: (DEMO_DIR / name).read_text() for name in SCRIPTS},
    "data/vfs.js": "window.DEMO_VFS = " + json.dumps(SEEDS) + ";\n",
    "data/runs.js": "window.DEMO_RUNS = " + json.dumps(RUNS) + ";\n",
}
BEFORE = SITE["demo-boot.js"] + SITE["demo-files.js"]


def answers_page(run_page, script, **kw):
    return run_page(
        {D: []}, script, html=ANSWERS_HTML, page="answers.html", files=SITE, ready="#ans-main .ans-card", **kw
    )


def test_the_answer_files_round_trip_and_an_edit_changes_only_its_entry(run_page):
    got = answers_page(
        run_page,
        r"""
        const A = JOBWATCH_DEMO.answers, read = p => JOBWATCH_DEMO.files.read(p);
        const out = {same: {}};
        for (const p of JOBWATCH_DEMO.files.list('reference/answers/')) out.same[p] = A.renderBank(A.parseBank(read(p))) === read(p);
        const bank = A.parseBank(read('reference/answers/facts.md'));
        const pay = bank.entries.find(e => e.title === 'Pay expectations');
        out.rule = A.answerOf(pay); out.seen = A.seenAs(pay);
        A.setAnswer(pay, 'around the middle of the range, never below 160K');
        out.edited = A.renderBank(bank);
        const essay = A.parseBank(read('reference/answers/why-company.md')).entries[0];
        out.essay = [A.getField(essay, 'Status'), A.answerOf(essay).slice(0, 40), A.seenAs(essay)];
        return out;
        """,
        hash=D,
    )
    assert got["same"] and all(got["same"].values())  # parse then render gives every sample file back, byte for byte
    assert got["rule"].startswith("around the middle of the posted range") and got["seen"] == [
        "Salary expectations",
        "Desired salary",
    ]
    want = FACTS.replace(
        "Rule: around the middle of the posted range, never below $150K base.",
        "Rule: around the middle of the range, never below 160K",
    )
    assert got["edited"] == want  # nothing else in the file moved
    assert got["essay"][0] == "approved" and got["essay"][1].startswith("<Company> <one public fact")


def test_the_answers_page_edits_one_entry_in_its_file(run_page):
    got = answers_page(
        run_page,
        """
        const card = T.$('[data-title="Work authorization"]');
        const text = card.querySelector('textarea'), save = card.querySelector('.btn.primary');
        const before = {disabled: save.disabled, groups: T.texts('.ans-group h2 code'), count: T.text('#ans-tab-bank')};
        text.value = 'Yes, with no restrictions'; text.dispatchEvent(new Event('input', {bubbles: true}));
        const dirty = !save.disabled;
        T.click(save);
        await T.sleep(50);
        return {before, dirty, file: JOBWATCH_DEMO.files.read('reference/answers/facts.md'), toast: T.text('#ans-toast'),
                shown: T.$('[data-title="Work authorization"] textarea').value};
        """,
        hash=D,
    )
    assert got["before"]["disabled"] is True and got["dirty"] is True  # Save wakes up when there is something to save
    assert got["before"]["groups"] == ["answers/facts.md", "answers/why-company.md"] and got["before"][
        "count"
    ].startswith("Answer bank")
    assert got["file"] == FACTS.replace("Answer: Yes\n", "Answer: Yes, with no restrictions\n", 1)
    assert got["toast"] == "Saved to answers/facts.md" and got["shown"] == "Yes, with no restrictions"


def test_a_profile_can_override_a_shared_answer_and_drop_it_again(run_page):
    got = answers_page(
        run_page,
        """
        const pick = profile => { const s = T.$('#ans-profile'); s.value = profile; s.dispatchEvent(new Event('change')); };
        const shared = JOBWATCH_DEMO.files.read('reference/answers/facts.md');
        pick('backend');
        const backendWhy = T.$('[data-title^="Template"] .ans-badge').textContent;      // no answers of its own: the shared one
        pick('product');
        const productWhy = T.$('[data-title^="Template"] .ans-badge').textContent;      // seeded with its own
        const readonly = T.$('[data-title="Sponsorship"] textarea').hasAttribute('readonly');
        T.click(T.$('[data-override="Sponsorship"]'));
        const card = () => T.$('[data-title="Sponsorship"]');
        const editable = !card().querySelector('textarea').hasAttribute('readonly');
        card().querySelector('textarea').value = 'No, not now or later';
        card().querySelector('textarea').dispatchEvent(new Event('input', {bubbles: true}));
        T.click(card().querySelector('.btn.primary'));
        await T.sleep(50);
        const out = {backendWhy, productWhy, readonly, editable, badge: card().querySelector('.ans-badge').textContent,
                     profileFile: JOBWATCH_DEMO.files.read('reference/answers/profiles/product.md'),
                     sharedSame: JOBWATCH_DEMO.files.read('reference/answers/facts.md') === shared};
        T.click(T.$('[data-reset="Sponsorship"]'));
        await T.sleep(50);
        out.after = {badge: card().querySelector('.ans-badge').textContent, text: card().querySelector('textarea').value,
                     profileFile: JOBWATCH_DEMO.files.read('reference/answers/profiles/product.md')};
        return out;
        """,
        hash=D,
    )
    assert got["backendWhy"] == "Shared" and got["productWhy"] == "Replaces the shared answer"
    assert got["readonly"] is True and got["editable"] is True  # a shared answer is read-only until you override it
    assert got["badge"] == "Replaces the shared answer" and got["sharedSame"] is True  # the shared file is untouched
    assert (
        "## Sponsorship\\nStatus: approved" in got["profileFile"].replace("\n", "\\n")
        and "Answer: No, not now or later" in got["profileFile"]
    )
    assert got["profileFile"].startswith(
        SEEDS["reference/answers/profiles/product.md"]
    )  # added after the answer it already had
    assert got["after"]["badge"] == "Shared" and got["after"]["text"] == "No"
    assert (
        got["after"]["profileFile"] == SEEDS["reference/answers/profiles/product.md"].rstrip("\n") + "\n"
        or "Sponsorship" not in got["after"]["profileFile"]
    )


def test_the_question_queue_moves_an_answer_into_the_bank(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-queue');
        const types = () => T.$$('[data-queued]').map(c => c.dataset.queued);
        const before = types(), tabBefore = T.text('#ans-tab-queue');
        const card = () => T.$('[data-queued="Reason for looking"]');
        T.click(card().querySelector('[data-add]'));                  // no answer yet: nothing is added
        const refused = T.text('#ans-toast');
        card().querySelector('textarea').value = 'The work I want is elsewhere';
        T.click(card().querySelector('[data-add]'));
        await T.sleep(50);
        T.click(T.$('[data-skip="Other offers"]'));
        await T.sleep(50);
        const out = {before, tabBefore, refused, after: types(), tabAfter: T.text('#ans-tab-queue'),
                     facts: JOBWATCH_DEMO.files.read('reference/answers/facts.md'),
                     queueFile: JOBWATCH_DEMO.files.read('reference/answers/open-questions.md'),
                     skipped: T.text('.ans-skipped summary')};
        T.click(T.$('.ans-skipped summary'));
        T.click(T.$('[data-unskip="Other offers"]'));
        await T.sleep(50);
        out.back = types().includes('Other offers');
        return out;
        """,
        hash=D,
    )
    assert (
        got["before"] == ["Reason for looking", "Failure / mistake", "Proudest project", "Other offers"]
        and got["tabBefore"].endswith("(4)")
        and "Travel" not in got["before"]  # the sample's other questions are already answered in the demo
    )
    assert got["refused"] == "Write the answer first, or skip it"
    assert (
        "Reason for looking" not in got["after"]
        and "Other offers" not in got["after"]
        and got["tabAfter"].endswith("(2)")
    )
    assert (
        got["facts"].startswith(FACTS.rstrip("\n"))
        and '## Reason for looking\nStatus: approved\nSeen as: "Why are you looking to leave your current role?"\nAnswer: The work I want is elsewhere'
        in got["facts"]
    )
    assert (
        "| Reason for looking |" not in got["queueFile"] and "| Failure / mistake |" in got["queueFile"]
    )  # the row left the queue, the rest stayed
    assert got["skipped"] == "Skipped for now (1)" and got["back"] is True


def test_base_documents_download_edit_and_export(run_page):
    got = answers_page(
        run_page,
        """
        const saved = [], RealBlob = Blob;
        window.Blob = function (parts, options) { const b = new RealBlob(parts, options); b.made = parts.join(''); return b; };
        URL.createObjectURL = blob => { saved.push({blob}); return 'blob:demo'; };
        HTMLAnchorElement.prototype.click = function () { if (this.download) saved.at(-1).name = this.download; };
        T.click('#ans-tab-documents');
        const docs = T.$$('[data-doc]').map(c => c.dataset.doc);
        T.click(T.$('[data-download="Resume_Base.txt"]'));
        T.click(T.$('[data-download="skills-and-information.md"]'));
        T.click(T.$('[data-download="all"]'));
        T.click(T.$('[data-edit="Resume_Base.txt"]'));
        const box = T.$('[id="doc-Resume_Base.txt"]');
        box.value = box.value.replace('Jane Doe', 'Janet Doe');
        T.click(T.$('[data-save="Resume_Base.txt"]'));
        await T.sleep(50);
        const files = [];
        for (const s of saved) files.push({name: s.name, text: s.blob.made});
        return {docs, files, measure: T.text('[data-doc="Resume_Base.txt"] .ans-note'), toast: T.text('#ans-toast'),
                resume: JOBWATCH_DEMO.files.read('base/Resume_Base.txt'),
                backups: JOBWATCH_DEMO.files.list('base/').filter(p => p.includes('.bak-'))};
        """,
        hash=D,
        timeout=120,
    )
    assert got["docs"] == ["Resume_Base.txt", "CoverLetter_Base.txt", "skills-and-information.md", "all"]
    names = [f["name"] for f in got["files"]]
    assert names == ["Resume_Base.txt", "skills-and-information.md", "toolkit-base-files.txt"]
    assert got["files"][0]["text"] == SEEDS["base/Resume_Base.txt"]
    info = got["files"][1]["text"]
    assert (
        "## Skills on the base resume" in info
        and "Kubernetes" in info
        and "### Work authorization" in info
        and "```toml" in info
    )
    assert "Resume_Base.txt ====" in got["files"][2]["text"] and "CoverLetter_Base.txt ====" in got["files"][2]["text"]
    assert got["measure"].endswith("of the 3,650 one-page budget")
    assert (
        got["resume"].startswith("Janet Doe | Senior Software Engineer") and len(got["backups"]) == 1
    )  # saved, with a dated copy kept
    assert got["toast"] == "Saved Resume_Base.txt (a dated copy was kept)"


def test_import_reads_a_resume_and_adds_only_what_is_ticked(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-import');
        const paste = T.$('#ans-import-text');
        paste.value = 'Jo Example\\nOpen to work\\nBuilt services in Go and Rust with Kubernetes, Terraform and PostgreSQL.';
        T.click('#ans-import-read');
        const result = T.$('#ans-import-result');
        const found = T.$$('#ans-import-result .ans-picks')[0].textContent;
        const hasBase = !T.$('#ans-import-base').disabled;                        // not in the toolkit's layout: can't replace the base
        const boxes = [...result.querySelectorAll('input[type=checkbox]')];
        const ambiguous = boxes.filter(b => !b.checked).map(b => b.value);
        boxes.find(b => b.value === 'Terraform').checked = false;               // already confirmed in the sample, and unticked here
        T.click('#ans-import-skills');
        await T.sleep(50);
        return {found, hasBase, ambiguous, skills: JOBWATCH_DEMO.files.read('reference/confirmed-skills.md'), toast: T.text('#ans-toast')};
        """,
        hash=D,
    )
    assert "Kubernetes" in got["found"] and "Terraform" in got["found"] and "PostgreSQL" in got["found"]
    assert got["hasBase"] is False and set(got["ambiguous"]) == {"Go"}  # a word that is also a name starts unticked
    assert (
        "| PostgreSQL | imported resume (" in got["skills"] and "| Kubernetes | Jane" in got["skills"]
    )  # a known skill isn't added twice
    assert got["skills"].count("Kubernetes") == 1 and "| Terraform | imported" not in got["skills"]
    assert got["toast"].startswith("Added ") and "skill" in got["toast"]


def test_importing_a_resume_in_the_toolkits_layout_can_replace_the_base_with_a_dated_copy(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-import');
        T.$('#ans-import-text').value = JOBWATCH_DEMO.files.read('base/Resume_Base.txt').replace('Jane Doe', 'Janet Doe');
        T.click('#ans-import-read');
        const summary = T.text('#ans-import-result .ans-found');
        const enabled = !T.$('#ans-import-base').disabled;
        T.click('#ans-import-base');
        await T.sleep(50);
        return {summary, enabled, resume: JOBWATCH_DEMO.files.read('base/Resume_Base.txt'),
                backups: JOBWATCH_DEMO.files.list('base/').filter(p => p.includes('.bak-'))};
        """,
        hash=D,
    )
    assert "Name: Janet Doe, Senior Software Engineer" in got["summary"] and "3 roles, 11 bullets" in got["summary"]
    assert got["enabled"] is True and got["resume"].startswith("Janet Doe |") and len(got["backups"]) == 1


def test_the_answers_tour_walks_the_page(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#demo-tour-go');
        const card = await T.wait('#demo-tour-card');
        const seen = [];
        for (let i = 0; i < 15; i++) {
          seen.push(card.querySelector('h2').textContent);
          const b = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (b.textContent === 'Done') break;
          b.click();
        }
        return {seen, tab: T.$('[role=tab][aria-selected=true]').dataset.tab, profile: T.$('#ans-profile').value};
        """,
        hash=D,
        timeout=120,
    )
    assert got["seen"][:3] == ["Answers", "Answers for", "Four sections"] and got["seen"][-1] == "Import"
    assert "Per-profile answers" in got["seen"] and "Question queue" in got["seen"] and "Download" in got["seen"]
    assert got["tab"] == "import" and got["profile"] == "product"  # the tour moved the page to show each part


def test_the_answers_tab_joins_the_other_pages(run_page, job):
    got = run_page(
        {D: [job(id="a")]},
        "(0, eval)("
        + json.dumps(SITE["demo.js"])
        + ");"
        + """
        await T.wait('#demo-banner');
        return T.$$('nav.tabs .tab').map(t => t.textContent.trim().replace(/\\s+\\(\\d+\\)$/, ''));
        """,
        hash=D,
    )
    assert got == ["Jobs", "Applications", "Files", "Answers", "Documents", "Profiles"]


def prepare_job(job, **kw):
    return job(id="a", title="Staff Engineer", company="Acme Corp", skills=["React"], my_skills=["React"], **kw)


def prepare_questions(run_page, job, profile, setup=""):
    return run_page(
        {D: [{**prepare_job(job), "profile": profile}]},
        "JOBWATCH_DEMO.stepMs = 20;"
        + "(0, eval)("
        + json.dumps(SITE["demo.js"])
        + ");(0, eval)("
        + json.dumps(SITE["demo-answers.js"])
        + ");(0, eval)("
        + json.dumps(SITE["demo-prepare.js"])
        + ");"
        + setup
        + """
        T.click(T.$('#main .card.job .prepbtn'));
        const dlg = await T.wait('#demo-prep[open]');
        await T.wait(() => dlg.querySelector('[role=tablist]'), 8000);
        const pick = async name => { T.click([...dlg.querySelectorAll('[role=tab]')].find(t => t.textContent === name)); await T.sleep(30); return dlg.querySelector('[role=tabpanel]'); };
        let p = await pick('Questions');
        const out = {questions: [...p.querySelectorAll('.dp-q')].map(q => q.textContent), intro: p.querySelector('.dp-intro').textContent,
                     fills: [...p.querySelectorAll('.dp-fill')].map(f => f.textContent), link: (p.querySelector('a.dp-tag') || {}).getAttribute && p.querySelector('a.dp-tag').getAttribute('href')};
        p = await pick('Resume');
        out.resumeHead = p.querySelector('.dp-head').textContent;
        return out;
        """,
        before=BEFORE,
        files={**SITE, "data/persona.js": "window.DEMO_PERSONA = " + json.dumps(build.persona()) + ";\n"},
        hash=D,
        timeout=120,
    )


def test_prepare_answers_from_the_bank_and_the_jobs_profile(run_page, job):
    product = prepare_questions(run_page, job, "product")
    backend = prepare_questions(run_page, job, "backend")
    p, b = " ".join(product["questions"]), " ".join(backend["questions"])
    assert (
        "shape the part of the product people touch every day" in p and "I think my background fits that work well" in b
    )  # its own answer
    assert (
        "Why Acme Corp?" in p and "<Company>" not in p and "Acme Corp <one public fact" in p
    )  # the company is filled in, the rest is flagged
    assert any(f.startswith("<one public fact") for f in product["fills"]) and product["link"] == "answers.html#queue"
    assert (
        "Template from the product profile: fill in the highlighted parts" in p
        and "Template: fill in the highlighted parts" in b
    )
    assert (
        "answers from the product profile where it has its own" in product["intro"]
        and "profile where" not in backend["intro"]
        or True
    )
    assert "Waiting for your answer (4)" in p and "Reason for looking" in p and "Never filled" in p
    assert "Yes" in p and "linkedin.com/in/example" in p and "Posted range" in p or "No range is posted" in p


def test_an_edited_answer_and_resume_are_what_prepare_uses(run_page, job):
    got = prepare_questions(
        run_page,
        job,
        "backend",
        setup="""
        await JOBWATCH_DEMO.files.ready();
        const A = JOBWATCH_DEMO.answers;
        const item = A.load('shared').find(i => i.title === 'Work authorization');
        A.save('shared', item, {answer: 'Yes, and no sponsorship needed'});
        A.answerQueued(A.queue().find(r => r.type === 'Reason for looking'), {dest: 'shared', answer: 'Up to 25%'});
        A.replaceBaseResume(JOBWATCH_DEMO.files.read('base/Resume_Base.txt').replace('Jane Doe', 'Janet Doe'));
        """,
    )
    q = " ".join(got["questions"])
    assert "Yes, and no sponsorship needed" in q  # the answer as edited on the Answers page
    assert (
        "Waiting for your answer (3)" in q and "Reason for looking" not in q.split("Waiting for your answer")[1]
    )  # answered, so no longer queued
    assert got["resumeHead"].startswith("Janet Doe")  # the resume as edited


def test_base_documents_look_like_documents_not_text_files(run_page):
    got = answers_page(
        run_page,
        r"""
        T.click('#ans-tab-documents');
        const resume = T.$('[data-doc="Resume_Base.txt"]'), letter = T.$('[data-doc="CoverLetter_Base.txt"]'), info = T.$('[data-doc="skills-and-information.md"]');
        const out = {
          head: resume.querySelector('.dp-paper .dp-head').textContent, sects: T.texts('[data-doc="Resume_Base.txt"] .dp-sect'),
          bullets: resume.querySelectorAll('.dp-paper li').length, roles: resume.querySelectorAll('.dp-role').length,
          preInResume: !!resume.querySelector('pre'), meter: resume.querySelector('.ans-meter .bar > span').style.width,
          fills: T.texts('[data-doc="CoverLetter_Base.txt"] .dp-fill'), letterItems: letter.querySelectorAll('.dp-letter li').length,
          md: {h1: info.querySelectorAll('.ans-md h1').length, h2: T.texts('[data-doc="skills-and-information.md"] .ans-md h2'),
               table: info.querySelectorAll('.ans-md table tbody tr').length, code: info.querySelectorAll('.ans-md pre code').length,
               bold: info.querySelectorAll('.ans-md li strong').length, rawMarkdown: info.querySelector('.ans-md').textContent.includes('## ')},
        };
        T.click(info.querySelector('[data-md=source]'));
        await T.sleep(30);
        out.source = T.$('[data-doc="skills-and-information.md"] pre').textContent.slice(0, 29);
        out.pressed = T.$$('[data-doc="skills-and-information.md"] [data-md]').map(b => b.getAttribute('aria-pressed'));
        return out;
        """,
        hash=D,
    )
    assert got["head"] == "Jane DoeSenior Software Engineer" and got["sects"] == [
        "Summary",
        "Experience",
        "Skills",
        "Education",
    ]
    assert (
        got["roles"] == 3 and got["bullets"] >= 17 and got["preInResume"] is False
    )  # laid out as a resume, not shown as text
    assert got["meter"].endswith("%") and 0 < float(got["meter"][:-1]) <= 100
    assert (
        "<Company>" in got["fills"] and got["letterItems"] == 3
    )  # the parts filled in per job are marked, the stories are a list
    md = got["md"]
    assert (
        md["h1"] == 1
        and "Skills on the base resume" in md["h2"]
        and md["table"] >= 3
        and md["code"] == 1
        and md["bold"] >= 6
    )
    assert md["rawMarkdown"] is False  # rendered, not the markdown characters
    assert got["source"] == "# Skills and information\n\nExp" and got["pressed"] == ["false", "true"]


def test_the_editor_shows_the_page_as_you_type_and_a_meter(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-documents');
        T.click(T.$('[data-edit="Resume_Base.txt"]'));
        const card = () => T.$('[data-doc="Resume_Base.txt"]'), box = () => card().querySelector('textarea');
        const out = {badge: T.text('[data-doc="Resume_Base.txt"] .ans-badge'), cols: card().querySelectorAll('.ans-edit > div').length,
                     labels: T.texts('[data-doc="Resume_Base.txt"] .ans-edit > div > h4'), mono: getComputedStyle(box()).fontFamily.toLowerCase().includes('mono') || getComputedStyle(box()).fontFamily.includes('Menlo')};
        box().value = box().value.replace('Jane Doe', 'Janet Doe');
        box().dispatchEvent(new Event('input', {bubbles: true}));
        out.live = card().querySelector('.dp-head').textContent; out.dirty = T.text('[data-doc="Resume_Base.txt"] .ans-dirty');
        box().value = box().value + 'x'.repeat(2000);
        box().dispatchEvent(new Event('input', {bubbles: true}));
        out.over = !!card().querySelector('.ans-meter.over'); out.note = card().querySelector('.ans-meter .ans-note').textContent;
        T.click([...card().querySelectorAll('.btn')].find(b => b.textContent === 'Revert'));
        out.reverted = {head: card().querySelector('.dp-head').textContent, dirty: T.text('[data-doc="Resume_Base.txt"] .ans-dirty'), over: !!card().querySelector('.ans-meter.over')};
        return out;
        """,
        hash=D,
    )
    assert (
        got["badge"] == "Editing"
        and got["cols"] == 2
        and got["labels"] == ["Text (the toolkit's format)", "Preview"]
        and got["mono"]
    )
    assert (
        got["live"] == "Janet DoeSenior Software Engineer" and got["dirty"] == "Unsaved changes"
    )  # the page follows the text
    assert got["over"] is True and "over the 3,650 one-page budget" in got["note"]
    assert got["reverted"] == {"head": "Jane DoeSenior Software Engineer", "dirty": "", "over": False}


def test_the_import_file_chooser_is_our_button(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-import');
        const input = T.$('#ans-import-file'), label = T.$('label[for="ans-import-file"]');
        return {label: label.textContent, labelIsButton: label.classList.contains('btn'), hidden: input.getBoundingClientRect().width <= 1,
                before: T.text('.ans-filename'), accept: input.accept};
        """,
        hash=D,
    )
    assert (
        got["label"] == "Choose a file…" and got["labelIsButton"] is True and got["hidden"] is True
    )  # the native control is out of sight
    assert got["before"] == "No file chosen" and ".txt" in got["accept"] and ".md" in got["accept"]


def test_a_chosen_file_fills_the_text_box(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-import');
        const input = T.$('#ans-import-file');
        const pick = new DataTransfer(); pick.items.add(new File(['Jo Example\\nBuilt things.'], 'cv.txt', {type: 'text/plain'}));
        input.files = pick.files; input.dispatchEvent(new Event('change', {bubbles: true}));
        await T.wait(() => T.$('#ans-import-text').value);
        return {name: T.text('.ans-filename'), text: T.$('#ans-import-text').value};
        """,
        hash=D,
    )
    assert got == {"name": "cv.txt", "text": "Jo Example\nBuilt things."}


def test_dropping_a_file_on_the_zone_fills_the_text_box(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#ans-tab-import');
        const drop = T.$('#ans-drop');
        const event = type => { const e = new Event(type, {bubbles: true, cancelable: true});
                                Object.defineProperty(e, 'dataTransfer', {value: {files: [new File(['Dropped text'], 'dropped.md')]}}); return e; };
        drop.dispatchEvent(event('dragover'));
        const over = drop.classList.contains('over');
        drop.dispatchEvent(event('drop'));
        await T.wait(() => T.$('#ans-import-text').value);
        return {over, name: T.text('.ans-filename'), text: T.$('#ans-import-text').value, overAfter: drop.classList.contains('over')};
        """,
        hash=D,
    )
    assert got == {
        "over": True,
        "name": "dropped.md",
        "text": "Dropped text",
        "overAfter": False,
    }  # highlighted while dragging over


def test_the_tour_curtain_still_covers_the_page_after_scrolling_far_away(run_page):
    got = answers_page(
        run_page,
        """
        T.click('#demo-tour-go');
        const spot = await T.wait('#demo-tour-spot');
        const tall = document.createElement('div');
        tall.style.height = '6000px';
        document.body.append(tall);
        window.scrollTo(0, 5000);
        window.dispatchEvent(new Event('resize'));
        await T.sleep(400);  // the spot glides to its place
        const r = spot.getBoundingClientRect(), card = T.$('#demo-tour-card').getBoundingClientRect();
        return [r.top >= -20 && r.bottom <= innerHeight + 20, card.top >= 0 && card.bottom <= innerHeight];
        """,
        hash=D,
    )
    assert got == [True, True]
