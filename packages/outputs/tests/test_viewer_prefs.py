"""The profiles page (preferences.html, #73) in headless Chrome: its TOML scanner and
editor against Python's tomllib, saving to a connected (fake) toolkit.toml with a backup,
a changelog line and undo, the snippet fallback, new profiles, the run command and the
stack-points preview. Made-up config (the sample) and jobs only."""

import datetime as dt
import difflib
import json
import tomllib
from pathlib import Path

import pytest

from rtk_core.config import Config
from rtk_core.testing import sandbox
from rtk_outputs.settings_data import settings_data

pytestmark = pytest.mark.slow

DAY = "2026-01-05"
SAMPLE = (Path(__file__).resolve().parents[3] / "examples" / "user" / "toolkit.toml").read_text()
READY = "#prefs[data-ready]"

# A fake home folder (as in test_viewer_applications.py): FAKE.files maps path -> text.
FAKE_FS = r"""
window.FAKE = {files: %s, writes: 0};
function fakeFile(path) {
  return {kind: "file", name: path.split("/").at(-1),
    queryPermission: async () => "granted", requestPermission: async () => "granted",
    getFile: async () => ({text: async () => {
      if (!(path in FAKE.files)) throw new DOMException("gone", "NotFoundError");
      return FAKE.files[path]; }}),
    createWritable: async () => { let buf = "";
      return {write: async t => { buf += t; }, close: async () => { FAKE.files[path] = buf; FAKE.writes++; }}; }};
}
function fakeDir(prefix) {
  return {kind: "directory", name: "user",
    queryPermission: async () => "granted", requestPermission: async () => "granted",
    getDirectoryHandle: async (n, o = {}) => {
      const p = prefix + n + "/";
      if (!o.create && !Object.keys(FAKE.files).some(k => k.startsWith(p))) throw new DOMException("no", "NotFoundError");
      return fakeDir(p); },
    getFileHandle: async (n, o = {}) => {
      const p = prefix + n;
      if (!(p in FAKE.files)) { if (!o.create) throw new DOMException("no", "NotFoundError"); FAKE.files[p] = ""; }
      return fakeFile(p); }};
}
window.showDirectoryPicker = async () => fakeDir("");
window.showOpenFilePicker = async () => [fakeFile("toolkit.toml")];
"""


def fake_fs(files):
    return FAKE_FS % json.dumps(files)


@pytest.fixture
def prefs(run_page, tmp_path, job):
    ctx = sandbox(tmp_path)
    settings = settings_data(ctx, {"React": 4, "Svelte": 2, "Elixir": 1})
    files = {
        "data/settings.js": f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.settings = {json.dumps(settings)};\n"
    }

    def run(script, before="", days=None, extra=None):
        return run_page(
            days or {DAY: [job()]},
            script,
            before=before,
            page="preferences.html",
            files={**files, **(extra or {})},
            ready=READY,
        )

    return run


# --------------------------------------------------------------------- TOML in the page
TRICKY = r'''# top comment
title = "a \"quoted\" \u00e9 string"   # trailing comment
literal = 'C:\path'
multi = """
two
lines"""
lit_multi = """\
  joined \
  up"""
raw = """ quote " in it """
n = 1_000
f = -0.5
e = 1e3
yes = true
when = 2026-01-05
when_time = 2026-01-05T09:30:00Z
arr = [
  1, 2,   # a comment inside
  3,
]
nested = [[1, 2], ["a", 'b']]
inline = { a = 1, "b c" = "x", d.e = true }
dotted.key = "v"
"quoted key" = 1

[plugins.stack.dealbreakers]
Go = '(?i)\bgo(lang)?\b'
"C#" = '(?i)c\#'

[[runs]]
n = 1
[[runs]]
n = 2
'''


def test_the_page_reads_toml_like_python(prefs):
    got = prefs(f"return [tomlParse({json.dumps(TRICKY)}), tomlParse({json.dumps(SAMPLE)})];")
    want = [tomllib.loads(TRICKY), tomllib.loads(SAMPLE)]
    want[0]["when"], want[0]["when_time"] = "2026-01-05", "2026-01-05T09:30:00Z"  # dates stay text in the page
    assert got == json.loads(json.dumps(want))


def test_bad_toml_is_an_error_not_a_guess(prefs):
    got = prefs(
        """
        const out = [];
        for (const t of ['a = 1\\na = 2\\n', 'x = [1, 2\\n', '[t]\\n[t]\\n', 'k = "open\\n', 'k = 1 2\\n']) {
          try { tomlParse(t); out.push("parsed"); } catch (e) { out.push(e instanceof TomlError ? "error" : String(e)); }
        }
        return out;
        """
    )
    assert got == ["error"] * 5


def changed_lines(before, after):
    return [
        ln for ln in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0) if ln[:1] in "+-"
    ][2:]


def test_edits_change_only_their_lines_and_keep_comments(prefs):
    base = SAMPLE
    got = prefs(
        f"""
        const t = {json.dumps(base)};
        return {{
          replace: setKey(t, ["plugins", "skills"], "my_skills", ["React", "Vue"]),
          add: setKey(t, ["plugins", "remote"], "other_remote_points", 7),
          newtable: setKey(t, ["profiles", "strict-stack", "plugins", "salary"], "salary_cap", 250000),
          remove: removeKey(t, ["profiles", "strict-stack", "plugins", "skills"], "common_points_each"),
          table: applyOps(t, [{{path: ["plugins", "stack"], key: "dealbreakers",
                                value: Object.assign({{}}, tomlParse(t).plugins.stack.dealbreakers, {{"Ruby": "(?i)\\\\bruby\\\\b"}})}}]),
        }};
        """
    )
    want = tomllib.loads(base)
    # a multi-line array stays multi-line and only its lines change
    r = tomllib.loads(got["replace"])
    assert r["plugins"]["skills"]["my_skills"] == ["React", "Vue"]
    r["plugins"]["skills"]["my_skills"] = want["plugins"]["skills"]["my_skills"]
    assert r == want
    assert "# Your skills, matched as whole words" in got["replace"]  # the comment above it stays
    assert 'my_skills = ["React", "Vue"]' in got["replace"]  # the file's double quotes; short enough for one line
    # a key missing from its table is added at the table's end
    assert tomllib.loads(got["add"])["plugins"]["remote"]["other_remote_points"] == 7
    old = next(ln for ln in base.splitlines() if ln.startswith("other_remote_points"))
    assert changed_lines(base, got["add"]) == ["-" + old, "+" + old.replace("= 4", "= 7", 1)]  # its comment stays
    # a new table goes right after the profile it belongs to
    nt = got["newtable"]
    assert tomllib.loads(nt)["profiles"]["strict-stack"]["plugins"]["salary"] == {"salary_cap": 250000}
    assert nt.index("[profiles.strict-stack.plugins.salary]") < nt.index("[profiles.frontend]")
    assert nt.index("[profiles.strict-stack.plugins.skills]") < nt.index("[profiles.strict-stack.plugins.salary]")
    # a removal takes just that line
    assert changed_lines(base, got["remove"]) == ["-common_points_each = 0"]
    # a table-valued setting changes key by key
    tb = tomllib.loads(got["table"])["plugins"]["stack"]["dealbreakers"]
    assert tb["Ruby"] == "(?i)\\bruby\\b" and len(tb) == len(want["plugins"]["stack"]["dealbreakers"]) + 1
    assert changed_lines(base, got["table"]) == ["+Ruby = '(?i)\\bruby\\b'"]


def test_what_it_cant_edit_safely_it_refuses(prefs):
    got = prefs(
        """
        const out = [];
        const tries = [
          ["[plugins]\\nskills = { my_skills = ['A'] }\\n", ["plugins", "skills"], "my_skills", ["B"]],
          ["[plugins]\\nskills.my_skills = ['A']\\n", ["plugins"], "skills", 1],
        ];
        for (const [t, path, k, v] of tries) {
          try { setKey(t, path, k, v); out.push("edited"); } catch (e) { out.push(e instanceof Refusal ? "refused" : String(e)); }
        }
        return out;
        """
    )
    assert got == ["refused", "refused"]


def test_the_changelog_line_goes_under_the_changelog_block(prefs):
    got = prefs(
        f"""return [addChangelog({json.dumps(SAMPLE)}, "From the profiles page: skills: my_skills, common_skills, "
            + "skill_points_each; profile strict-stack skills: common_points_each.", "2026-01-05"),
                   addChangelog("a = 1\\n", "x", "2026-01-05")];"""
    )
    text = got[0]["text"]
    assert got[0]["added"] and not got[1]["added"]
    lines = text.splitlines()
    i = lines.index("# 2026-01-05  From the profiles page: skills: my_skills, common_skills,")
    assert lines[i - 1].startswith("# YYYY-MM-DD") and lines[i + 1].startswith("#             ")
    assert lines[i + 2].startswith("# -----")
    assert tomllib.loads(text) == tomllib.loads(SAMPLE)


# --------------------------------------------------------------------- the page
SAVE_FLOW = """
await T.wait(() => $("conn").dataset.state === "ok");
// base: add a skill through the chips editor
document.getElementById("add-skills-my_skills").value = "Svelte";
T.click('[data-add="skills.my_skills"]');
// profile strict-stack only: common points
$("profile").value = "strict-stack"; $("profile").dispatchEvent(new Event("change"));
await T.wait(() => $("tgtname").textContent.includes("strict-stack"));
const radio = document.querySelector("input[name=target][value=profile]");
radio.checked = true; radio.dispatchEvent(new Event("change"));
const inp = document.querySelector('[data-field="skills.common_points_each"] input');
inp.value = "1"; inp.dispatchEvent(new Event("change"));
T.click("#review");
await T.wait(() => $("savedlg").open);
const pending = T.$$("#plist tr").map(r => r.dataset.change);
T.click("#save");
await T.wait(() => FAKE.writes > 0 && !$("toastundo").classList.contains("hidden"));
"""


@pytest.fixture
def connected(prefs):
    """Run a script on the page with the fake home folder connected."""

    def run(script, files=None):
        return prefs(
            "T.click('#connectfolder');\n" + script,
            before=fake_fs(files or {"toolkit.toml": SAMPLE}),
        )

    return run


def test_save_writes_only_the_changes_with_backup_changelog_and_undo(connected):
    got = connected(
        SAVE_FLOW
        + """
        const saved = FAKE.files["toolkit.toml"], files = Object.keys(FAKE.files), msg = T.text("#toastmsg");
        T.click("#toastundo");
        await T.wait(() => FAKE.files["toolkit.toml"] !== saved);  // (the dated backup counts as a write too)
        return {pending, saved, files, msg, undone: FAKE.files["toolkit.toml"]};
        """
    )
    today = dt.date.today()
    assert got["pending"] == ["plugins.skills.my_skills", "profiles.strict-stack.plugins.skills.common_points_each"]
    saved = tomllib.loads(got["saved"])
    want = tomllib.loads(SAMPLE)
    want["plugins"]["skills"]["my_skills"].append("Svelte")
    want["profiles"]["strict-stack"]["plugins"]["skills"]["common_points_each"] = 1
    assert saved == want  # nothing else changed
    diff = changed_lines(SAMPLE, got["saved"])
    assert "-common_points_each = 0" in diff and "+common_points_each = 1" in diff
    assert any(d.startswith(f"+# {today.isoformat()}  From the profiles page:") for d in diff)
    old_skills = SAMPLE[SAMPLE.index("my_skills = [") :].split("]", 1)[0] + "]"
    new_skills = (
        old_skills[:-1] + ',\n             "Svelte"]'
        if len(old_skills.splitlines()[-1]) > 70
        else old_skills[:-1] + ', "Svelte"]'
    )
    assert new_skills in got["saved"]  # same quotes, same hanging indent
    assert [d for d in diff if not d.startswith(("+#", "-#"))] == [
        "-common_points_each = 0",
        "+common_points_each = 1",
        "-" + old_skills.splitlines()[-1],
        *["+" + ln for ln in new_skills.splitlines()[len(old_skills.splitlines()) - 1 :]],
    ]
    assert f"toolkit.toml.bak-{today.strftime('%Y%m%d')}" in got["files"]  # the dated copy beside it
    assert "backup first" in got["msg"] and "changelog line added" in got["msg"]
    assert got["undone"] == SAMPLE
    assert Config(saved, None).profile("strict-stack")["plugins"]["skills"]["common_points_each"] == 1


def test_resetting_a_profile_override_removes_its_line(connected):
    got = connected(
        """
        await T.wait(() => $("conn").dataset.state === "ok");
        $("profile").value = "strict-stack"; $("profile").dispatchEvent(new Event("change"));
        await T.wait(() => T.$('[data-reset="skills.common_points_each"]'));
        T.click('[data-reset="skills.common_points_each"]');
        const origin = T.text('[data-field="skills.common_points_each"] .origin');
        T.click("#review");
        T.click("#save");
        await T.wait(() => FAKE.writes > 0);
        return {origin, text: FAKE.files["toolkit.toml"]};
        """
    )
    assert got["origin"] in ("Your settings", "Default")
    assert "strict-stack" in tomllib.loads(got["text"])["profiles"]
    assert "common_points_each" not in tomllib.loads(got["text"])["profiles"]["strict-stack"]["plugins"]["skills"]


def test_a_change_it_cant_make_safely_falls_back_to_the_snippet(connected):
    inline = SAMPLE.replace("[profiles.strict-stack.plugins.skills]\ncommon_points_each = 0\n", "").replace(
        '[profiles.strict-stack]\nextends = "default"',
        '[profiles.strict-stack]\nplugins = { skills = { common_points_each = 0 } }\nextends = "default"',
    )
    assert tomllib.loads(inline)["profiles"]["strict-stack"]["plugins"] == {"skills": {"common_points_each": 0}}
    got = connected(
        """
        await T.wait(() => $("conn").dataset.state === "ok");
        $("profile").value = "strict-stack"; $("profile").dispatchEvent(new Event("change"));
        const radio = document.querySelector("input[name=target][value=profile]");
        radio.checked = true; radio.dispatchEvent(new Event("change"));
        const inp = document.querySelector('[data-field="skills.common_points_each"] input');
        inp.value = "3"; inp.dispatchEvent(new Event("change"));
        T.click("#review");
        T.click("#save");
        await T.wait(() => $("snipbox").open && $("snippet").textContent.includes("Not saved"));
        return {writes: FAKE.writes, snippet: $("snippet").textContent, toast: T.text("#toastmsg")};
        """,
        files={"toolkit.toml": inline},
    )
    assert got["writes"] == 0
    assert got["toast"].startswith("Not saved:") and "inline" in got["toast"]
    assert "[profiles.strict-stack.plugins.skills]\ncommon_points_each = 3" in got["snippet"]


def test_not_connected_the_snippet_is_copied(prefs):
    got = prefs(
        """
        document.getElementById("add-skills-common_skills").value = "Jira";
        T.click('[data-add="skills.common_skills"]');
        T.click("#review");
        const disabled = $("save").disabled, hint = $("savehint").textContent;
        T.click("#copysnippet");
        await T.wait(() => T.clipboard.length);
        return {disabled, hint, conn: $("conn").dataset.state, clip: T.clipboard.at(-1)};
        """,
        before="window.showOpenFilePicker = undefined; window.showDirectoryPicker = undefined;",
    )
    assert got["disabled"] and got["conn"] == "unsupported" and "isn't connected" in got["hint"]
    snippet = got["clip"]
    assert "[plugins.skills]\ncommon_skills = " in snippet and "'Jira'" in snippet
    body = snippet.split("\n\n", 1)[1]
    assert "Jira" in tomllib.loads(body)["plugins"]["skills"]["common_skills"]


def test_a_new_profile_from_the_frontend_template_is_saved_as_its_own_tables(connected):
    got = connected(
        """
        await T.wait(() => $("conn").dataset.state === "ok");
        T.click("#newprofile");
        $("newname").value = "fe"; T.click('input[name=tpl][value=frontend]');
        T.click("#newok");
        await T.wait(() => $("profile").value === "fe");
        const cmd = $("cmd").textContent;
        T.click("#review");
        T.click("#save");
        await T.wait(() => FAKE.writes > 0);
        return {cmd, text: FAKE.files["toolkit.toml"]};
        """
    )
    data = tomllib.loads(got["text"])
    fe = data["profiles"]["fe"]
    assert fe["extends"] == "default" and fe["description"].startswith("Frontend-leaning")
    assert fe["plugins"]["backend_focus"] == {"backend_only_penalty": 12, "mainly_backend_penalty": 6}
    assert "[profiles.fe]" in got["text"] and "[profiles.fe.plugins.skills]" in got["text"]
    assert got["cmd"] == "scripts/jobwatch.sh --profile fe"
    cfg = Config(data, None)
    assert cfg.for_profile(cfg.profile("fe")).plugin_settings("skills")["common_points_each"] == 2


def test_the_run_command(prefs):
    got = prefs(
        """
        $("profile").value = "strict-stack"; $("profile").dispatchEvent(new Event("change"));
        await T.wait(() => $("rdays"));
        $("rdays").value = "7"; $("rdays").dispatchEvent(new Event("change"));
        $("rmax").value = "20"; $("rmax").dispatchEvent(new Event("input"));
        const one = $("cmd").textContent;
        const boxes = T.$$("[data-src]");
        boxes.slice(1).forEach(b => { b.checked = false; b.dispatchEvent(new Event("change")); });
        $("rdry").checked = true; $("rdry").dispatchEvent(new Event("change"));
        return {one, two: $("cmd").textContent, first: boxes.length ? boxes[0].dataset.src : "", n: boxes.length};
        """
    )
    assert got["one"] == "scripts/jobwatch.sh --profile strict-stack --days 7 --max-jobs 20"
    if got["n"] > 1:
        assert got["two"] == (
            f"scripts/jobwatch.sh --profile strict-stack --days 7 --sources {got['first']} --max-jobs 20 --dry-run --max-pages 3"
        )


def test_the_preview_rescores_stack_points_from_the_cards_skills(prefs, job):
    cards = [
        job(
            id="a",
            title="UI Engineer",
            score=60,
            my_skills=["React", "Git"],
            skills=["React", "Git"],
            score_why=["+12 your stack in the posting: React, Git"],
        ),
        job(
            id="b",
            title="Platform",
            score=50,
            my_skills=["React", "Node", "Node.js"],  # one tool twice: the preview counts it once
            skills=["React", "Node", "Node.js"],
            score_why=["+12 your stack in the posting: React, Node"],
        ),
        job(id="c", title="Prose", score=55, score_why=["+24 stack barely named (neutral; 1 tools named)"]),
    ]
    got = prefs(
        """
        document.getElementById("add-skills-common_skills").value = "Git";
        T.click('[data-add="skills.common_skills"]');
        const inp = document.querySelector('[data-field="skills.common_points_each"] input');
        inp.value = "0"; inp.dispatchEvent(new Event("change"));
        await T.wait(() => T.$("[data-preview]"));
        return {n: T.$("[data-preview]").dataset.preview, rows: T.$$("[data-move]").map(r => [r.dataset.move, r.lastChild.textContent])};
        """,
        days={DAY: cards},
    )
    assert got == {"n": "1", "rows": [["a", "60 → 54"]]}


# --------------------------------------------------------------------- the redesign
def test_sections_one_at_a_time_search_and_changed_only(prefs):
    got = prefs(
        """
        const visible = () => T.$$("#main section.sec").filter(s => !s.classList.contains("hidden")).map(s => s.dataset.sec);
        const first = visible();
        T.click('[data-nav="skills"]');
        const skills = visible(), saved = T.ls("jobwatch.prefs.section");
        T.type("#q", "points per skill");
        const search = visible(), shown = T.$$(".field:not(.hidden)").map(f => f.dataset.field);
        const navCount = T.text('[data-nav="skills"] .n');
        T.type("#q", "");
        $("changedonly").checked = true; $("changedonly").dispatchEvent(new Event("change"));
        const changed = T.$$(".field:not(.hidden)").map(f => f.dataset.o);
        $("changedonly").checked = false; $("changedonly").dispatchEvent(new Event("change"));
        return {first, skills, saved, search, shown, navCount, changed, back: visible()};
        """
    )
    assert got["first"] == ["overview"] and got["skills"] == ["skills"] and got["saved"] == "skills"
    assert got["search"] == ["skills"] and got["shown"] == ["skills.skill_points_each"] and got["navCount"] == "1"
    assert got["changed"] and "default" not in got["changed"]  # only what's set somewhere
    assert got["back"] == ["skills"]


def test_origins_are_coloured_labelled_and_explained(prefs):
    got = prefs(
        """
        const legend = T.$$(".legend .ob").map(b => b.dataset.o);
        T.click('[data-nav="skills"]');
        const f = T.$('[data-field="skills.skill_points_each"]'), before = f.dataset.o;
        const btn = f.querySelector(".info"), tip = document.getElementById(btn.getAttribute("aria-describedby"));
        btn.focus();
        const shown = getComputedStyle(tip).display, text = tip.textContent;
        const inp = f.querySelector("input"); inp.value = "4"; inp.dispatchEvent(new Event("change"));
        const after = T.$('[data-field="skills.skill_points_each"]');
        return {legend, before, shown, text, edit: after.dataset.o, badge: after.querySelector(".origin").textContent,
                nav: T.text('[data-nav="skills"] .n'), bar: T.text("#pcount"), barHidden: $("savebar").classList.contains("hidden")};
        """
    )
    assert got["legend"] == ["default", "base", "profile", "edit", "bad"]
    assert got["before"] == "base" and got["shown"] == "block" and "[plugins.skills]" in got["text"]
    assert got["edit"] == "edit" and got["badge"] == "Unsaved" and got["nav"] == "1"
    assert got["bar"] == "1 unsaved change" and not got["barHidden"]


def test_review_dialog_lists_changes_and_saves_the_edited_changelog_line(connected):
    got = connected(
        """
        await T.wait(() => $("conn").dataset.state === "ok");
        document.getElementById("add-skills-my_skills").value = "Svelte";
        T.click('[data-add="skills.my_skills"]');
        document.dispatchEvent(new KeyboardEvent("keydown", {key: "s", metaKey: true, bubbles: true, cancelable: true}));
        await T.wait(() => $("savedlg").open);
        const rows = T.$$("#plist tr").map(r => ({change: r.dataset.change, where: r.querySelector("td.where").textContent,
          diff: r.querySelector(".ba").textContent, check: r.lastChild.textContent}));
        $("clog").value = "Added Svelte from the profiles page.";
        T.click("#save");
        await T.wait(() => FAKE.writes > 0 && !$("savedlg").open);
        return {rows, text: FAKE.files["toolkit.toml"]};
        """
    )
    (skills,) = got["rows"]
    assert skills["change"] == "plugins.skills.my_skills" and skills["where"] == "[plugins.skills]"
    assert "+ Svelte" in skills["diff"] and "✓" in skills["check"]
    assert "Added Svelte from the profiles page." in got["text"]
    assert "Svelte" in tomllib.loads(got["text"])["plugins"]["skills"]["my_skills"]


TITLES = ["Senior Platform Engineer", "Frontend Engineer", "Staff Platform Engineer, Infra", "Backend Engineer"]


def test_regex_tester_translates_highlights_and_uses_the_pattern(prefs, job):
    cards = [job(id=str(i), title=t, description=f"We build {t.lower()} things.") for i, t in enumerate(TITLES)]
    got = prefs(
        r"""
        const conv = pyToJs("(?i)\\bplatform\\b");
        const named = pyToJs("(?P<x>ab)(?P=x)"), poss = pyToJs("a++");
        const btn = T.$('[data-pairs="title_bonus.patterns"] [data-test]');
        btn.click();
        await T.wait(() => $("rxdlg").open && $("rxsaved").dataset.total);
        T.type("#rxpat", "(?i)\\bplatform\\b");
        T.type("#rxsample", "Platform team, platform work");
        const marks = T.$$("#rxhl mark").length, count = T.text("#rxcount");
        const saved = T.text("#rxsaved"), hits = T.$$("#rxres li").length;
        T.type("#rxpat", "(?P<x>Platform)");
        const notes = Number(($("rxnotes").querySelector("[data-rxnotes]") || {dataset: {}}).dataset.rxnotes || 0);
        T.type("#rxpat", "(?i)\\bplatform\\b");
        T.click("#rxuse");
        const pend = pendingList().map(e => [e.plugin, e.key, e.value]);
        return {conv: [conv.src, conv.flags, !!conv.error], named: [named.src, named.notes.length], poss: !!poss.error,
                marks, count, saved, hits, notes, pend};
        """,
        days={DAY: cards},
    )
    assert got["conv"] == ["\\bplatform\\b", "i", False]
    assert got["named"] == ["(?<x>ab)\\k<x>", 2] and got["poss"]
    assert got["marks"] == 2 and got["count"] == "2 matches in your text"
    assert got["saved"] == "matches 2 of 4 saved titles" and got["hits"] == 2
    assert got["notes"] >= 1
    ((plugin, key, value),) = got["pend"]
    assert (plugin, key) == ("title_bonus", "patterns") and value[0][0] == "(?i)\\bplatform\\b"


def test_templates_include_blank_and_backend_leaning(prefs):
    got = prefs(
        """
        T.click("#newprofile");
        const tpls = T.$$("input[name=tpl]").map(r => r.value), first = T.$("input[name=tpl]:checked").value;
        $("newname").value = "be"; T.click('input[name=tpl][value=backend]'); T.click("#newok");
        await T.wait(() => $("profile").value === "be");
        const be = clone(PEND.prof.be);
        T.click("#newprofile");
        $("newname").value = "start"; T.click("#newok");
        await T.wait(() => $("profile").value === "start");
        return {tpls, first, be, plain: clone(PEND.prof.start)};
        """
    )
    assert got["tpls"][:2] == ["blank", "frontend"]
    assert {"fullstack", "backend", "platform", "data", "mobile"} <= set(got["tpls"])
    assert got["first"] == "blank"
    assert got["be"]["plugins"]["backend_focus"] == {"backend_only_penalty": 0, "mainly_backend_penalty": 0}
    assert "back" in got["be"]["plugins"]["title_bonus"]["patterns"][0][0]
    assert got["plain"]["plugins"] == {} and got["plain"]["meta"]["extends"] == "be"  # extends the profile in view


def test_preferences_keeps_the_same_page_tabs_as_the_results_page(prefs):
    got = prefs(
        """
        const tabs = [...T.$$('nav.tabs > .tab')];
        return {labels: tabs.map(t => t.textContent.trim()), hrefs: tabs.map(t => t.getAttribute('href')),
                current: tabs.filter(t => t.getAttribute('aria-current') === 'page').map(t => t.textContent.trim()),
                styled: getComputedStyle(T.$('nav.tabs')).borderTopWidth, theme: !!T.$('.topbar [data-theme-switch] input')};
        """
    )
    assert got["labels"] == ["Jobs", "Applications", "Files", "Profiles"]
    assert got["hrefs"] == ["index.html", "index.html#applications", "index.html#files", "preferences.html"]
    assert got["current"] == ["Profiles"] and got["styled"] == "1px" and got["theme"]  # the shared tab styles apply


def test_demo_note_ties_the_profiles_to_the_run_types(prefs):
    demo_js = (Path(__file__).resolve().parents[3] / "demo" / "demo.js").read_text()
    runs = {
        "order": ["all", "be"],
        "runs": {
            "all": {"label": "All boards", "blurb": "Together.", "days": {}},
            "be": {"label": "Backend & platform", "blurb": "Backend boards.", "days": {}},
        },
    }
    got = prefs(
        f"""
        (0, eval)({json.dumps(demo_js)});
        await T.wait('#demo-profilenote tbody tr');
        const rows = T.$$('#demo-profilenote tbody tr').map(r => [...r.children].map(c => c.textContent.trim()));
        const buttons = T.$$('#demo-profilenote button').length;
        T.click(T.$('#demo-profilenote button'));
        await T.sleep(50);
        return {{rows, buttons, profile: T.$('#profile').value, tour: !!T.$('#demo-tour-go')}};
        """,
        extra={"data/runs.js": "window.DEMO_RUNS = " + json.dumps(runs) + ";\n"},
    )
    assert got["rows"][0][:2] == ["All boards", "not a profile"] and got["rows"][1][:2] == ["Backend & platform", "be"]
    assert got["buttons"] == 1 and got["tour"]  # "All boards" has no profile to open


def test_demo_preferences_tour_opens_each_section(prefs):
    demo_js = (Path(__file__).resolve().parents[3] / "demo" / "demo.js").read_text()
    got = prefs(
        f"""
        (0, eval)({json.dumps(demo_js)});
        T.click(T.$('#demo-tour-go'));
        const card = await T.wait('#demo-tour-card');
        const seen = [], shown = {{}};
        for (let i = 0; i < 30; i++) {{
          const title = card.querySelector('h2').textContent;
          seen.push(title);
          for (const s of ['skills', 'scoring', 'advanced']) {{
            const sec = T.$('#sec-' + s);
            if (sec && !sec.classList.contains('hidden')) shown[title] = s;
          }}
          const b = [...card.querySelectorAll('button')].find(x => /^(Next|Done)$/.test(x.textContent));
          if (b.textContent === 'Done') break;
          b.click();
        }}
        return {{seen, shown}};
        """,
    )
    for title in (
        "Pages",
        "Profile",
        "Where changes go",
        "Search settings",
        "Colours",
        "Skills",
        "Scoring",
        "Advanced",
        "Saving",
    ):
        assert title in got["seen"], title
    assert (
        got["shown"]["Skills"] == "skills"
        and got["shown"]["Scoring"] == "scoring"
        and got["shown"]["Advanced"] == "advanced"
    )


SET_Q = """
const search = text => { const q = T.$('#termsq'); q.value = text; q.dispatchEvent(new Event('input', {bubbles: true})); };
const names = () => T.$$('#termslist button.term').map(b => b.dataset.term);
"""


def test_browse_terms_search_letters_and_adding(prefs):
    got = prefs(
        SET_Q
        + """
        T.click('[data-nav=skills]');
        T.click(await T.wait('[data-browse="skills.my_skills"]'));
        await T.wait('#termsdlg[open]');
        const out = {title: T.text('#termstitle'), total: names().length};
        out.rail = T.$$('#termsrail button').map(b => b.textContent + (b.disabled ? '-' : ''));
        out.haveReact = T.$('#termslist button.term[data-term="React"]').disabled;      // already in the list
        out.count0 = T.text('#termscount'); out.add0 = T.$('#termsadd').disabled;
        search('kube');
        out.kube = names();
        T.click(T.$('#termslist button.term[data-term="Kubernetes"]'));
        out.pressed = T.$('#termslist button.term[data-term="Kubernetes"]').getAttribute('aria-pressed');
        out.count1 = T.text('#termscount'); out.addLabel = T.$('#termsadd').textContent;
        search('Zorblax');
        out.custom = T.text('#termslist button.custom');
        T.click(T.$('#termslist button.custom'));
        out.count2 = T.text('#termscount');
        search('');
        T.click(T.$('#termsrail button[data-letter=K]'));
        await T.sleep(80);
        out.scrolled = T.$('#termslist').scrollTop > 0;
        out.current = T.$$('#termsrail button[aria-current=true]').map(b => b.textContent);
        T.click(T.$('[data-src=selected]'));
        out.selected = names();
        T.click('#termsadd');
        await T.sleep(50);
        out.closed = !T.$('#termsdlg').open;
        out.chips = T.$$('[data-list="skills.my_skills"] .chip.new').map(c => c.dataset.item);
        return out;
        """
    )
    assert got["title"].startswith("Add to ") and got["total"] > 600  # an extensive catalog, not a handful
    assert (
        got["rail"][0] == "A" and got["rail"][-1].startswith("#") and len(got["rail"]) == 27 and "K" in got["rail"]
    )  # # is greyed: no term starts with a digit
    assert got["haveReact"] is True and got["count0"].endswith("pick any, then add") and got["add0"] is True
    assert "Kubernetes" in got["kube"] and all("kube" in n.lower() for n in got["kube"])  # search narrows the list
    assert got["pressed"] == "true" and got["count1"] == "1 selected" and got["addLabel"] == "Add 1"
    assert (
        got["custom"] == "Add “Zorblax” as a new term" and got["count2"] == "2 selected"
    )  # type a term that isn't listed
    assert got["scrolled"] is True and got["current"] == ["K"]  # the letter rail jumps, and follows the scroll
    assert sorted(got["selected"]) == ["Kubernetes", "Zorblax"] and got["closed"] is True
    assert sorted(got["chips"]) == ["Kubernetes", "Zorblax"]  # added to the list as pending changes


def test_browse_terms_offers_what_other_profiles_use(prefs):
    got = prefs(
        SET_Q
        + """
        T.click('[data-nav=skills]');
        T.click(await T.wait('[data-browse="skills.common_skills"]'));
        await T.wait('#termsdlg[open]');
        const sources = T.$$('#termssrc button').map(b => b.dataset.src);
        T.click(T.$('[data-src=others]'));
        return {sources, others: names().sort(), tags: T.$$('#termslist button.term .tp').map(s => s.textContent).filter((v, i, a) => a.indexOf(v) === i)};
        """
    )
    assert "others" in got["sources"] and "selected" in got["sources"]
    assert got["others"] == [
        "APIs",
        "CI/CD",
        "Docker",
        "Git",
        "REST",
        "SQL",
    ]  # what the frontend profile counts as common
    assert got["tags"] == ["in frontend"]


def test_browse_terms_for_unwanted_stacks_and_title_words(prefs):
    got = prefs(
        SET_Q
        + """
        T.click('[data-nav=unwanted]');
        T.click(await T.wait('[data-browse="stack.dealbreakers"]'));
        await T.wait('#termsdlg[open]');
        search('zig');
        T.click(T.$('#termslist button.term[data-term="Zig"]'));
        T.click('#termsadd');
        await T.sleep(50);
        const out = {row: !!T.$('[data-table="stack.dealbreakers"] tr[data-key="Zig"]'),
                     pattern: (T.$('[data-table="stack.dealbreakers"] tr[data-key="Zig"] input.rx') || {}).value};
        T.click('[data-nav=focus]');
        T.click(await T.wait('[data-browse="title_bonus.patterns"]'));
        await T.wait('#termsdlg[open]');
        out.kind = names().includes('Staff') && names().includes('Platform') && !names().includes('Kubernetes');
        const before = T.$$('[data-pairs="title_bonus.patterns"] input.rx').length;
        search('platform');
        T.click(T.$('#termslist button.term[data-term="Platform"]'));
        T.click('#termsadd');
        await T.sleep(50);
        const rows = T.$$('[data-pairs="title_bonus.patterns"] input.rx').map(i => i.value);
        out.added = rows.length - before; out.words = rows.filter(v => v.includes('Platform'));
        return out;
        """
    )
    assert (
        got["row"] is True and got["pattern"] == r"(?i)(?<![\w.#+])Zig(?![\w#+])"
    )  # a whole-word pattern, as typing it would make
    assert got["kind"] is True  # title fields get title words, not technologies
    assert got["added"] == 1 and got["words"] == [r"(?i)(?<![\w.#+])Platform(?![\w#+])"]


def test_the_terms_catalog_is_sorted_out_and_has_no_duplicates(prefs):
    got = prefs(
        """
        const out = {};
        for (const kind of ['tech', 'titles']) {
          const names = RTK_TERMS[kind].map(([n]) => n.toLowerCase());
          out[kind] = {n: names.length, dupes: names.length - new Set(names).size, blank: RTK_TERMS[kind].filter(([n, c]) => !n.trim() || !c).length};
        }
        return out;
        """
    )
    assert got["tech"]["n"] > 800 and got["titles"]["n"] > 100
    assert got["tech"]["dupes"] == got["titles"]["dupes"] == 0 and got["tech"]["blank"] == got["titles"]["blank"] == 0


# every write-in list where a catalog of terms makes sense, with one term its dialog must offer
BROWSE_FIELDS = {
    "skills.my_skills": "Kubernetes",
    "skills.common_skills": "Docker",
    "skills.known_tools": "Kubernetes",
    "stack.dealbreakers": "Zig",
    "stack.less_preferred": "Zig",
    "stack.flags": "Snowflake",
    "title.exclude_words": "Intern",
    "title.area_words": "Platform",
    "title.role_words": "Engineer",
    "title_bonus.patterns": "Staff",
    "wording.banned": "significantly",
    "wording.shared_credit": "co-designed",
    "applied.stale_pending_statuses": "Ghosted",
    "stack.reject_on_title": "Go",
}


def test_every_suitable_write_in_list_can_browse_terms(prefs):
    got = prefs(
        """
        const sections = {};
        for (const x of T.$$('[data-browse]')) sections[x.dataset.browse] = x.closest('section.sec').dataset.sec;
        const opened = {};
        for (const [key, sec] of Object.entries(sections)) {
          T.click(T.$('[data-nav=' + sec + ']')); await T.sleep(20);
          T.click(T.$('[data-browse="' + key + '"]'));
          await T.wait('#termsdlg[open]');
          opened[key] = {title: T.text('#termstitle'), names: T.$$('#termslist button.term').map(b => b.dataset.term), placeholder: T.$('#termsq').placeholder};
          T.$('#termsdlg').close();
        }
        return {sections, opened};
        """
    )
    assert set(got["sections"]) == set(BROWSE_FIELDS)  # exactly the lists where a catalog makes sense
    for key, term in BROWSE_FIELDS.items():
        assert term in got["opened"][key]["names"], (key, term)
    assert (
        got["opened"]["wording.banned"]["names"] != got["opened"]["skills.my_skills"]["names"]
    )  # each list gets its own catalog
    assert "Ghosted" in got["opened"]["applied.stale_pending_statuses"]["names"]
    assert (
        "Kubernetes" not in got["opened"]["title.area_words"]["names"]
        and "Kubernetes" not in got["opened"]["wording.banned"]["names"]
    )
    # a title rejection can only name a dealbreaker: its list is the profile's own, not a catalog
    strict = got["opened"]["stack.reject_on_title"]
    assert strict["title"].startswith("Choose from your ") and strict["placeholder"] == "Search your dealbreakers"
    assert "Kubernetes" not in strict["names"] and len(strict["names"]) < 40


def test_choosing_a_dealbreaker_name_cannot_add_a_typed_term(prefs):
    got = prefs(
        """
        T.click('[data-nav=unwanted]');
        T.$('#add-stack-dealbreakers').value = 'Zig';             // a new dealbreaker, which a title rejection may now name
        T.click('[data-add="stack.dealbreakers"]');
        await T.wait('[data-table="stack.dealbreakers"] tr[data-key="Zig"]');
        T.click('[data-nav=advanced]');
        T.click(await T.wait('[data-browse="stack.reject_on_title"]'));
        await T.wait('#termsdlg[open]');
        const search = text => { const q = T.$('#termsq'); q.value = text; q.dispatchEvent(new Event('input', {bubbles: true})); };
        search('Zorblax');
        const custom = !!T.$('#termslist button.custom'), empty = T.text('#termslist');
        search('zig');
        const offered = T.$$('#termslist button.term').map(b => b.dataset.term);
        T.click(T.$('#termslist button.term:not(:disabled)'));
        T.click('#termsadd');
        await T.sleep(50);
        return {custom, empty, offered, chips: T.$$('[data-list="stack.reject_on_title"] .chip.new').map(c => c.dataset.item)};
        """
    )
    assert (
        got["custom"] is False and "No matching terms" in got["empty"]
    )  # nothing outside the dealbreakers can be typed in
    assert got["offered"] == ["Zig"] and got["chips"] == ["Zig"]


def test_scoring_knobs_are_collapsed_with_a_one_line_state(prefs):
    got = prefs(
        """
        T.click('[data-nav=scoring]');
        const cards = T.$$('#sec-scoring details.plug.tune');
        const out = {plugins: cards.map(c => c.dataset.plugin), open: cards.map(c => c.open),
                     states: cards.map(c => c.querySelector('summary .tune-state').textContent.replace(/\\s+/g, ' ').trim()),
                     all: T.$$('#sec-scoring [data-tune-all]').map(b => b.dataset.tuneAll),
                     visibleFields: T.$$('#sec-scoring .field').filter(f => f.checkVisibility()).length,
                     lists: T.$$('[data-nav=skills]').length};
        T.click('[data-nav=focus]');
        out.focus = T.$$('#sec-focus > .plug, #sec-focus > details.plug').map(c => c.dataset.plugin + (c.classList.contains('tune') ? ':tune' : ':open'));
        return out;
        """
    )
    assert got["plugins"] == ["salary", "remote", "freshness", "warnings", "required_section"]
    assert not any(got["open"]) and got["visibleFields"] == 0  # nothing is spread out by default
    assert all("settings" in s or "setting" in s for s in got["states"]) and got["all"] == ["open", "close"]
    # a group of lists or patterns (the title bonuses) is a choice, not a knob: it stays open
    assert "title_bonus:open" in got["focus"] and "backend_focus:tune" in got["focus"]


def test_a_collapsed_group_opens_on_demand_keeps_open_while_editing_and_is_remembered(prefs):
    got = prefs(
        """
        T.click('[data-nav=scoring]');
        const card = () => T.$('#sec-scoring details[data-plugin=salary]');
        T.click(card().querySelector('summary'));
        await T.sleep(60);
        const out = {opened: card().open, visible: T.$$('#sec-scoring details[data-plugin=salary] .field').filter(f => f.checkVisibility()).length,
                     stored: JSON.parse(localStorage.getItem('jobwatch.prefs.open'))};
        const input = card().querySelector('[data-field="salary.salary_points"] input');
        input.value = '41'; input.dispatchEvent(new Event('change', {bubbles: true}));      // an edit re-draws the page
        await T.sleep(60);
        out.stillOpen = card().open;
        out.state = card().querySelector('summary .tune-chip').textContent;
        T.click('[data-tune-all=close]');
        await T.sleep(60);
        out.closedAll = T.$$('#sec-scoring details.tune').filter(d => d.open).length;
        out.stored2 = JSON.parse(localStorage.getItem('jobwatch.prefs.open'));
        T.click('[data-tune-all=open]');
        await T.sleep(60);
        out.openAll = T.$$('#sec-scoring details.tune').filter(d => d.open).length;
        return out;
        """
    )
    assert got["opened"] is True and got["visible"] == 3 and got["stored"] == ["salary"]
    assert (
        got["stillOpen"] is True and "Points for a top salary: 41" in got["state"]
    )  # an unsaved change is shown on the card
    assert got["closedAll"] == 0 and got["stored2"] == []  # Collapse all closes every group, and that is remembered
    assert got["openAll"] == 5


def test_searching_finds_a_setting_inside_a_collapsed_group_and_leaves_them_collapsed_after(prefs):
    got = prefs(
        """
        const search = v => { const q = T.$('#q'); q.value = v; q.dispatchEvent(new Event('input', {bubbles: true})); };
        search('fully remote');
        await T.sleep(60);
        const found = T.$$('#main .field').filter(f => f.checkVisibility()).map(f => f.dataset.field);
        const summaries = T.$$('#main details.tune > summary').filter(s => s.checkVisibility()).length;
        search('');
        T.click('[data-nav=scoring]');
        await T.sleep(60);
        return {found, summaries, openAfter: T.$$('#sec-scoring details.tune').filter(d => d.open).length,
                stored: localStorage.getItem('jobwatch.prefs.open')};
        """
    )
    assert (
        "remote.fully_remote_points" in got["found"] and got["summaries"] == 0
    )  # shown straight away, without the cards around it
    assert got["openAfter"] == 0 and got["stored"] in (None, "[]")  # a search doesn't leave things open
