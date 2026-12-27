"""The preferences page (preferences.html, #73) in headless Chrome: its TOML scanner and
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

    def run(script, before="", days=None):
        return run_page(
            days or {DAY: [job()]}, script, before=before, page="preferences.html", files=files, ready=READY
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
        f"""return [addChangelog({json.dumps(SAMPLE)}, "From the preferences page: skills: my_skills, common_skills, "
            + "skill_points_each; profile strict-stack skills: common_points_each.", "2026-01-05"),
                   addChangelog("a = 1\\n", "x", "2026-01-05")];"""
    )
    text = got[0]["text"]
    assert got[0]["added"] and not got[1]["added"]
    lines = text.splitlines()
    i = lines.index("# 2026-01-05  From the preferences page: skills: my_skills, common_skills,")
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
const pending = T.texts("#plist li");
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
    assert got["pending"] == [
        "plugins.skills.my_skills → "
        + json.dumps(tomllib.loads(SAMPLE)["plugins"]["skills"]["my_skills"] + ["Svelte"], separators=(",", ":"))[:160],
        "profiles.strict-stack.plugins.skills.common_points_each → 1",
    ]
    saved = tomllib.loads(got["saved"])
    want = tomllib.loads(SAMPLE)
    want["plugins"]["skills"]["my_skills"].append("Svelte")
    want["profiles"]["strict-stack"]["plugins"]["skills"]["common_points_each"] = 1
    assert saved == want  # nothing else changed
    diff = changed_lines(SAMPLE, got["saved"])
    assert "-common_points_each = 0" in diff and "+common_points_each = 1" in diff
    assert any(d.startswith(f"+# {today.isoformat()}  From the preferences page:") for d in diff)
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
        T.click("#save");
        await T.wait(() => FAKE.writes > 0);
        return {origin, text: FAKE.files["toolkit.toml"]};
        """
    )
    assert got["origin"] == "[plugins]" or got["origin"] == "default"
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
        T.click("#save");
        await T.wait(() => !$("snippet").classList.contains("hidden"));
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
        const disabled = $("save").disabled;
        T.click("#copysnippet");
        await T.wait(() => T.clipboard.length);
        return {disabled, conn: $("conn").dataset.state, clip: T.clipboard.at(-1)};
        """,
        before="window.showOpenFilePicker = undefined; window.showDirectoryPicker = undefined;",
    )
    assert got["disabled"] and got["conn"] == "unsupported"
    snippet = got["clip"]
    assert "[plugins.skills]\ncommon_skills = " in snippet and "'Jira'" in snippet
    body = snippet.split("\n\n", 1)[1]
    assert "Jira" in tomllib.loads(body)["plugins"]["skills"]["common_skills"]


def test_a_new_profile_from_the_frontend_template_is_saved_as_its_own_tables(connected):
    got = connected(
        """
        await T.wait(() => $("conn").dataset.state === "ok");
        T.click("#newprofile");
        $("newname").value = "fe"; $("newtemplate").value = "frontend";
        T.click("#newok");
        await T.wait(() => $("profile").value === "fe");
        const cmd = $("cmd").textContent;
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
            my_skills=["React"],
            skills=["React"],
            score_why=["+6 your stack in the posting: React"],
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
