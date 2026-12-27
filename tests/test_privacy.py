"""No file git would track mentions the user.

The identifying strings are read at test time from the user's PRIVATE files
(CLAUDE.local.md, user/reference/applicant-profile.toml, user/toolkit.toml),
so this test file itself contains nothing personal. On a machine without those
files (a fresh clone) it skips.
"""

import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "CLAUDE.local.md"
PROFILE = ROOT / "user" / "reference" / "applicant-profile.toml"
CONFIG = ROOT / "user" / "toolkit.toml"


def identifying_strings():
    """Strings that identify the user: name, nickname, contact details, employers,
    form location city, file prefix, and anything listed in [privacy]
    never_in_tracked of user/toolkit.toml (e.g. a private plugin's site)."""
    found = set()
    text = LOCAL.read_text()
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
    if PROFILE.exists():
        p = tomllib.loads(PROFILE.read_text())
        found.add(p.get("work", {}).get("current_employer", ""))
        found.add(p.get("location", {}).get("form_location", "").split(",")[0])
    if CONFIG.exists():
        cfg = tomllib.loads(CONFIG.read_text())
        for prefix in (
            cfg.get("plugins", {}).get("applied", {}).get("file_prefix", ""),
            cfg.get("documents", {}).get("file_prefix", ""),
        ):
            if len(prefix) >= 2:
                found.add(prefix)
        found.update(cfg.get("privacy", {}).get("never_in_tracked", []))
    return {s for s in found if len(s) >= 2}


def tracked_files():
    r = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [ROOT / f for f in r.stdout.splitlines() if (ROOT / f).is_file()]


@pytest.mark.skipif(not LOCAL.exists(), reason="no CLAUDE.local.md (fresh clone): nothing private to look for")
@pytest.mark.skipif(not shutil.which("git") or not (ROOT / ".git").exists(), reason="needs git")
def test_no_personal_details_in_tracked_files():
    needles = identifying_strings()
    assert len(needles) >= 3, f"couldn't read enough identifying details from {LOCAL.name}"
    pattern = re.compile(
        "|".join(rf"(?<![\w]){re.escape(n)}(?![\w])" for n in sorted(needles, key=len, reverse=True)), re.I
    )
    hits = []
    for f in tracked_files():
        try:
            text = f.read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(line):
                hits.append(f"{f.relative_to(ROOT)}:{n}: …{line[max(0, m.start() - 30) : m.end() + 30]}…")
    assert not hits, "personal details in files git would track:\n" + "\n".join(hits[:40])
