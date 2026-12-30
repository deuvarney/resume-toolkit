"""Edit profile from a job card (#165): the results page, in headless Chrome, with a made-up config."""

import importlib.util
import json
import tomllib
from pathlib import Path

import pytest

# the fake connected folder the page data tests use
SPEC = importlib.util.spec_from_file_location("pagedata_fakes", Path(__file__).with_name("test_viewer_pagedata.py"))
FAKES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FAKES)
DAY, fake_fs = FAKES.DAY, FAKES.fake_fs

pytestmark = pytest.mark.slow

CONFIG = """# CHANGELOG
# -----------------------------
config_version = 2

[plugins.skills]
my_skills = ["React", "TypeScript"]  # keep this comment

[plugins.title]
area_words = ["frontend", "software"]
exclude_words = ["manager"]
"""


def card(job):
    return job(title="Senior Platform Engineer", skills=["React", "Kotlin", "C++"], my_skills=["React"])


OPEN = """
const toml = () => FAKE.files["toolkit.toml"];
const chip = name => T.$$('#main .card.job .chips.skills span.chip').find(c => c.textContent.includes(name));
const written = async before => T.wait(() => toml() !== before)
  .catch(e => { throw new Error(e.message + ' | toast: ' + T.text('#toastmsg') + ' | dialog: ' + T.text('#editdlg[open]')); });
await connectFolder();
let before = toml();
"""


def choose(name, choice):
    return f"""
        before = toml();
        chip({json.dumps(name)}).click();
        T.click(await T.wait('#editdlg[open] [data-choice={choice}]'));
        await written(before);
    """


def test_a_skill_on_a_card_can_be_owned_refused_or_flagged(run_page, job):
    got = run_page(
        {DAY: [card(job)]},
        OPEN
        + """
        chip("React").click();
        const off = !T.$('#editdlg[open]');
        T.click('#editprof');
        T.$$('#main .chip.more').forEach(b => b.click());
        """
        + choose("Kotlin", "have")
        + "const have = toml();"
        + choose("Kotlin", "breaker")
        + "const breaker = toml();"
        + choose("C++", "none")
        + """
        const none = toml();
        T.click('#toastundo');
        await written(none);
        return {off, have, breaker, none, undone: toml(), pressed: T.$('#editprof').getAttribute('aria-pressed'),
                role: chip("React").getAttribute('role'), backups: Object.keys(FAKE.files).filter(k => k.includes('.bak-')).length};
        """,
        before=fake_fs({"toolkit.toml": CONFIG}),
    )
    assert got["off"] and got["pressed"] == "true" and got["role"] == "button" and got["backups"] == 1
    have, breaker, none = (tomllib.loads(got[k])["plugins"] for k in ("have", "breaker", "none"))
    assert have["skills"]["my_skills"] == ["React", "TypeScript", "Kotlin"]
    assert "# keep this comment" in got["have"] and "Kotlin: i have this." in got["have"]
    assert "dealbreakers" not in got["have"]  # no empty tables added
    assert breaker["skills"]["my_skills"] == ["React", "TypeScript"]
    assert breaker["stack"]["dealbreakers"]["Kotlin"] == r"(?i)(?<![\w+#])Kotlin(?![\w+#])"
    assert none["stack"]["less_preferred"]["C++"] == r"(?i)(?<![\w+#])C\+\+(?![\w+#])"
    assert got["undone"] == got["breaker"]


def test_title_words_can_be_wanted_or_excluded(run_page, job):
    got = run_page(
        {DAY: [card(job)]},
        OPEN
        + """
        T.click('#editprof');
        T.$$('#main .chip.more').forEach(b => b.click());
        T.click('.titlewords');
        await T.wait('#editdlg[open]');
        const words = T.texts('#editdlg .word > span:first-child');
        const axe = await T.axe(T.$('#editdlg'));
        T.click('[data-word=platform][data-list=area_words]');
        await written(before);
        const wanted = toml();
        T.click('.titlewords');
        await T.wait('#editdlg[open]');
        T.click('[data-word=senior][data-list=exclude_words]');
        await written(wanted);
        return {words, axe, wanted, excluded: toml()};
        """,
        before=fake_fs({"toolkit.toml": CONFIG}),
        axe=True,
    )
    assert got["words"] == [
        "senior",
        "platform",
        "engineer",
        "senior platform",
        "platform engineer",
        "senior platform engineer",
    ]
    assert got["axe"] == [], got["axe"]
    assert tomllib.loads(got["wanted"])["plugins"]["title"]["area_words"] == ["frontend", "software", "platform"]
    assert tomllib.loads(got["excluded"])["plugins"]["title"]["exclude_words"] == ["manager", "senior"]


def test_without_connected_files_it_shows_what_to_paste(run_page, job):
    got = run_page(
        {DAY: [card(job)]},
        """
        T.click('#editprof');
        T.$$('#main .chip.more').forEach(b => b.click());
        T.$$('#main .chips.skills span.chip').find(c => c.textContent.includes('Kotlin')).click();
        T.click(await T.wait('#editdlg[open] [data-choice=breaker]'));
        return (await T.wait('#editdlg[open] pre')).textContent;
        """,
    )
    assert "[plugins.stack.dealbreakers]" in got and "Kotlin" in got


PROFILES = (
    CONFIG
    + """
[profiles.default]
sources = ["boards"]

[profiles.strict]
extends = "default"
"""
)

APPLICANT = """[location]
home_states = ["OR", "NM"]  # mine
commute_area = []
"""


def test_a_change_can_go_to_one_profile_and_a_phrase_can_be_a_title_word(run_page, job):
    got = run_page(
        {DAY: [card(job)]},
        OPEN
        + """
        T.click('#editprof');
        T.$$('#main .chip.more').forEach(b => b.click());
        T.click('.titlewords');
        await T.wait('#editdlg[open]');
        const shown = () => T.$('#editdlg input[type=checkbox][value=strict]').offsetParent !== null;
        if (shown()) throw new Error('profile boxes show while Every profile is chosen');
        T.click('#editdlg input[value=some]');
        if (!shown()) throw new Error('profile boxes stay hidden');
        T.click('#editdlg input[type=checkbox][value=strict]');
        T.$('#editphrase').value = 'Developer  Experience';
        T.click('#editphrase-add');
        T.click('[data-word="developer experience"][data-list=area_words]');
        await written(before);
        return toml();
        """,
        before=fake_fs({"toolkit.toml": PROFILES}),
    )
    data = tomllib.loads(got)
    assert data["plugins"]["title"]["area_words"] == ["frontend", "software"]  # every profile: untouched
    words = data["profiles"]["strict"]["plugins"]["title"]["area_words"]
    assert words == ["frontend", "software", "developer experience"]


def test_warnings_rejected_rows_and_descriptions_lead_to_their_settings(run_page, job):
    warned = card(job)
    warned.update(
        warnings=[{"stacks": ["Location"], "reason": "hybrid days", "line": "Two days in Austin"}],
        has_required_section=False,
        description="We use Kotlin and PostgreSQL every day.",
    )
    rejected = job(id="acme-2", status="rejected", blockers=["Rust"], blocker_line="Rust required")
    got = run_page(
        {DAY: [warned, rejected]},
        OPEN
        + """
        const fix = label => T.$$('#main .fix').find(b => b.textContent === label);
        const hidden = () => T.$$('#main .fix').every(b => b.offsetParent === null);
        if (!hidden()) throw new Error('change buttons show while not editing');
        T.click('#editprof');
        const labels = T.texts('#main .fix');
        fix('Location rules…').click();
        await T.wait('#editdlg[open]');
        const axe = await T.axe(T.$('#editdlg'));
        T.$('#editdlg [aria-label="Add to home states"]').value = 'wa';
        T.click('[data-add=home_states]');
        await T.wait(() => FAKE.files['reference/applicant-profile.toml'].includes('WA'));
        const states = FAKE.files['reference/applicant-profile.toml'];
        before = toml();
        fix('Change Rust…').click();
        T.click(await T.wait('#editdlg[open] [data-choice=have]'));
        await written(before);
        T.click('#main .card.job .desc-toggle');
        await T.wait('.desc-body mark.hl');
        const marks = T.$$('.desc-body mark.hl').map(m => m.textContent + ' ' + m.className.split(' ')[1]);
        T.click('.desc-body mark.hl-known');
        await T.wait('#editdlg[open]');
        return {labels, axe, states, skills: toml(), marks, asked: T.text('#editdlg h2')};
        """,
        before=fake_fs({"toolkit.toml": CONFIG, "reference/applicant-profile.toml": APPLICANT}),
        axe=True,
    )
    assert {"Location rules…", "Change…", "Change Rust…", "Title words…"} <= set(got["labels"])
    assert got["axe"] == [], got["axe"]
    assert tomllib.loads(got["states"])["location"]["home_states"] == ["OR", "NM", "WA"] and "# mine" in got["states"]
    assert "Rust" in tomllib.loads(got["skills"])["plugins"]["skills"]["my_skills"]
    assert got["marks"] == ["Kotlin hl-known", "PostgreSQL hl-known"] and got["asked"] == "Kotlin"


def test_the_choices_wrap_inside_the_dialog(run_page, job):
    got = run_page(
        {DAY: [card(job)]},
        OPEN
        + """
        T.click('#editprof');
        chip("React").click();
        const dlg = await T.wait('#editdlg[open]');
        T.head = [T.text('#editdlg-kind'), T.text('#editdlg-h')];
        return [T.head].concat(T.$$('#editdlg .choices button').map(b => [b.scrollWidth - b.clientWidth,
          Math.round(b.getBoundingClientRect().right - dlg.getBoundingClientRect().right)]));
        """,
        before=fake_fs({"toolkit.toml": CONFIG}),
        window=(420, 800),
    )
    head, got = got[0], got[1:]
    assert head == ["Skill", "React"]
    assert len(got) == 4 and all(over <= 0 and past <= 0 for over, past in got), got
