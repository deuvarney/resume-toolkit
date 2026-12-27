"""Changelog fragments: each change adds its own file under changes/, so open PRs
never edit the same lines of CHANGELOG.md.

    changes/<issue-or-slug>.md     one or more "- **Thing** ..." bullets, as they'll
                                   appear under "## Unreleased"

`uv run toolkit changelog` shows the pending entries; `--collect` moves them into
CHANGELOG.md under "## Unreleased" (in file-name order) and deletes the fragments,
at release time; `--check BASE` fails when the branch changes packages/ without
adding a fragment (opt out with "[skip changelog]" in a commit message).
"""

import os
import subprocess
from pathlib import Path

FRAGMENTS = "changes"
HEADING = "## Unreleased"
SKIP = "[skip changelog]"


def fragments(repo):
    d = Path(repo) / FRAGMENTS
    return sorted(p for p in d.glob("*.md") if p.name.lower() != "readme.md") if d.is_dir() else []


def pending(repo):
    """The entries the fragments add, in order, as one block of text."""
    parts = [p.read_text().strip() for p in fragments(repo)]
    return "\n".join(p for p in parts if p) + ("\n" if any(parts) else "")


def collect(repo):
    """Move every fragment into CHANGELOG.md under "## Unreleased"; return how many."""
    repo = Path(repo)
    files = fragments(repo)
    block = pending(repo)
    if not block:
        return 0
    log = repo / "CHANGELOG.md"
    text = log.read_text()
    if HEADING not in text:
        raise ValueError(f"{log.name} has no '{HEADING}' heading to add the entries under")
    head, _, rest = text.partition(HEADING)
    rest = rest.lstrip("\n")
    gap = "\n" if rest.startswith("## ") else ""  # nothing unreleased yet: blank line before the last release
    log.write_text(f"{head}{HEADING}\n\n{block}{gap}{rest}")
    for f in files:
        f.unlink()
    return len(files)


def git_env():
    """The environment without git's GIT_* variables. Inside a git hook they point at the
    repository being committed to, and would redirect a git command run anywhere else."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True, env=git_env()).stdout


def check(repo, base):
    """None when the branch is fine; otherwise why it needs a fragment."""
    changed = _git(repo, "diff", "--name-only", "--diff-filter=ACMRD", f"{base}...HEAD").split()
    if not any(f.startswith("packages/") for f in changed):
        return None
    added = _git(repo, "diff", "--name-only", "--diff-filter=A", f"{base}...HEAD").split()
    if any(f.startswith(FRAGMENTS + "/") and f.endswith(".md") for f in added):
        return None
    if SKIP in _git(repo, "log", "--format=%B", f"{base}..HEAD"):
        return None
    return (
        f"this branch changes packages/ but adds no changelog fragment: add {FRAGMENTS}/<issue-or-slug>.md "
        f"with its '- **...**' entry (see {FRAGMENTS}/README.md), or put '{SKIP}' in a commit message"
    )
