"""No file git would track mentions the user.

The identifying strings are read at test time from the user's PRIVATE files
(CLAUDE.local.md, user/reference/applicant-profile.toml, user/toolkit.toml),
so this test file itself contains nothing personal. In a git worktree they're read
from the main checkout. On a machine without those files (a fresh clone) it skips.
"""

import base64
import binascii
import hashlib
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# git commands here never take git's GIT_* variables: inside the pre-commit hook they
# point at the repository being committed to and would redirect commands run elsewhere.
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def private_root(root=ROOT):
    """Where the private files are: this checkout, or, in a `git worktree` (which has
    no git-ignored files), the main checkout it belongs to."""
    if (root / "CLAUDE.local.md").exists():
        return root
    try:
        common = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
            env=GIT_ENV,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return root
    main = Path(common).parent
    return main if (main / "CLAUDE.local.md").exists() else root


PRIVATE = private_root()
LOCAL = PRIVATE / "CLAUDE.local.md"
PROFILE = PRIVATE / "user" / "reference" / "applicant-profile.toml"
CONFIG = PRIVATE / "user" / "toolkit.toml"


def identifying_strings(local=LOCAL, profile=PROFILE, config=CONFIG):
    """Strings that identify the user: name, nickname, contact details, employers,
    form location city, file prefix, and anything listed in [privacy]
    never_in_tracked of user/toolkit.toml (e.g. a private plugin's site)."""
    found = set()
    text = local.read_text()
    m = re.search(r"^- ([^,\n]+), goes by ([^.\n]+)\.", text, re.M)
    if m:
        found.add(m.group(1).strip())  # full name
        found.update(w for w in m.group(1).split() if len(w) >= 4)
        found.add(m.group(2).strip())  # nickname / initials
    block = re.search(r"Contact block[^\n]*\n+```\n(.+?)\n```", text, re.S)
    if block:
        for part in block.group(1).split("|"):
            part = part.strip()
            found.add(part)
            if "linkedin.com/in/" in part:
                found.add(part.rsplit("/in/", 1)[1].strip("/"))  # LinkedIn handle
    found.update(r.strip() for r in re.findall(r"^\| (?:current|previous|oldest) role \| ([^|]+) \|", text, re.M))
    if profile.exists():
        p = tomllib.loads(profile.read_text())
        found.add(p.get("work", {}).get("current_employer", ""))
        found.add(p.get("location", {}).get("form_location", "").split(",")[0])
    if config.exists():
        cfg = tomllib.loads(config.read_text())
        for prefix in (
            cfg.get("plugins", {}).get("applied", {}).get("file_prefix", ""),
            cfg.get("documents", {}).get("file_prefix", ""),
        ):
            if len(prefix) >= 2:
                found.add(prefix)
        found.update(cfg.get("privacy", {}).get("never_in_tracked", []))
    return {s for s in found if len(s) >= 2}


def sample_strings():
    """The same strings as the fictional user's files hold. `toolkit init` copies those in as a start, and
    until they are edited their made-up names aren't anyone's details."""
    sample = ROOT / "examples"
    return identifying_strings(
        sample / "CLAUDE.local.md",
        sample / "user" / "reference" / "applicant-profile.toml",
        sample / "user" / "toolkit.toml",
    )


# Unmodified third-party files whose minified code is full of two-letter names (which
# can collide with a short nickname or initials): skipped only while their content is
# exactly the pinned release (SHA-256), so any change to them is checked as usual.
# Updating axe-core means updating its hash here.
VENDORED = {
    "packages/outputs/tests/vendor/axe.min.js": "29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c"
}


def is_vendored(rel, path):
    want = VENDORED.get(rel)
    if want is None:
        return False
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest() == want
    except OSError:
        return False


# A file of embedded pictures. Their base64 is compressed bytes, where two-letter initials turn up by chance.
PICTURES = "packages/outputs/src/rtk_outputs/whats-new-shots.js"
JPEG = re.compile(r"data:image/jpeg;base64,([A-Za-z0-9+/]+={0,2})")


def without_pictures(text):
    """`text` with each embedded JPEG's bytes left out; anything else that only claims to be one stays."""

    def drop(m):
        try:
            data = base64.b64decode(m.group(1), validate=True)
        except binascii.Error:
            return m.group(0)
        return (
            "data:image/jpeg;base64," if data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9") else m.group(0)
        )

    return JPEG.sub(drop, text)


def tracked_files():
    r = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [ROOT / f for f in r.stdout.splitlines() if (ROOT / f).is_file() and not is_vendored(f, ROOT / f)]


@pytest.mark.skipif(not LOCAL.exists(), reason="no CLAUDE.local.md (fresh clone): nothing private to look for")
@pytest.mark.skipif(not shutil.which("git") or not (ROOT / ".git").exists(), reason="needs git")
def test_no_personal_details_in_tracked_files():
    found = identifying_strings()
    assert len(found) >= 3, f"couldn't read enough identifying details from {LOCAL.name}"
    needles = found - sample_strings()
    if not needles:
        pytest.skip(f"{LOCAL.name} and user/ are still the samples: nothing private to look for")
    pattern = re.compile(
        "|".join(rf"(?<![\w]){re.escape(n)}(?![\w])" for n in sorted(needles, key=len, reverse=True)), re.I
    )
    hits = []
    for f in tracked_files():
        try:
            text = f.read_text()
        except UnicodeDecodeError:
            continue
        if f.relative_to(ROOT).as_posix() == PICTURES:
            text = without_pictures(text)
        for n, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(line):
                hits.append(f"{f.relative_to(ROOT)}:{n}: …{line[max(0, m.start() - 30) : m.end() + 30]}…")
    assert not hits, "personal details in files git would track:\n" + "\n".join(hits[:40])


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_private_files_are_found_from_a_worktree(tmp_path, monkeypatch):
    def git(*args, cwd):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=GIT_ENV)

    main = tmp_path / "main"
    main.mkdir()
    git("init", "-q", "-b", "main", cwd=main)
    (main / "README.md").write_text("x\n")
    git("add", "README.md", cwd=main)
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "init", cwd=main)
    git("worktree", "add", "-q", "-b", "side", str(tmp_path / "side"), cwd=main)
    side = tmp_path / "side"
    # as inside a pre-commit hook: GIT_DIR points at another repository (a decoy here)
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    git("init", "-q", cwd=decoy)
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(decoy / ".git" / "index"))
    assert private_root(side) == side  # no private files anywhere: stays put (and the guard skips)
    (main / "CLAUDE.local.md").write_text("private\n")
    assert private_root(side).resolve() == main.resolve()
    assert private_root(main) == main
    assert not (decoy / ".git" / "refs" / "heads" / "side").exists()  # nothing reached the decoy


def test_vendored_files_are_skipped_only_while_unchanged(tmp_path):
    rel = "packages/outputs/tests/vendor/axe.min.js"
    real = ROOT / rel
    assert is_vendored(rel, real)  # the pinned release
    edited = tmp_path / "axe.min.js"
    edited.write_bytes(real.read_bytes() + b"\n// someone's details")  # same header, extra text
    assert not is_vendored(rel, edited)
    assert not is_vendored("packages/outputs/tests/other.js", real)  # only that one path


def test_only_real_picture_data_is_left_out_of_the_scan():
    jpeg = base64.b64encode(b"\xff\xd8\xff secret \xff\xd9").decode()
    text = base64.b64encode(b"just text, not a picture").decode()
    got = without_pictures(f'a: "data:image/jpeg;base64,{jpeg}", b: "data:image/jpeg;base64,{text}", c: "name"')
    assert jpeg not in got and text in got and 'c: "name"' in got


def test_the_samples_own_names_are_not_taken_for_yours(tmp_path):
    sample = (ROOT / "examples" / "CLAUDE.local.md").read_text()
    mine = tmp_path / "CLAUDE.local.md"
    none = tmp_path / "none.toml"
    mine.write_text(sample)  # as `toolkit init` leaves it
    assert sample_strings() and not identifying_strings(mine, none, none) - sample_strings()
    mine.write_text(sample.replace("Jane Doe, goes by Jane.", "Quilla Vantongeren, goes by QV."))  # partly edited
    assert identifying_strings(mine, none, none) - sample_strings() == {
        "Quilla Vantongeren",
        "Quilla",
        "Vantongeren",
        "QV",
    }
