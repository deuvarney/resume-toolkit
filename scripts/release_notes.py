#!/usr/bin/env python3
"""Print the release notes for a version tag: that version's section of CHANGELOG.md. Fails when the tag,
the package version and the changelog don't agree.

    python3 scripts/release_notes.py v1.2.3
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def notes(tag: str, changelog: str, version: str) -> str:
    if tag != f"v{version}":
        raise ValueError(f"tag {tag} doesn't match the package version {version} (expected v{version})")
    heading = rf"(?m)^## {re.escape(version)}(?: \(\d{{4}}-\d{{2}}-\d{{2}}\))?[ \t]*$"
    found = re.search(heading, changelog)
    if not found:
        raise ValueError(f"CHANGELOG.md has no '## {version}' section")
    body = re.split(r"(?m)^## ", changelog[found.end() :])[0].strip()
    if not body:
        raise ValueError(f"the '## {version}' section of CHANGELOG.md is empty")
    return body


def package_version() -> str:
    source = (ROOT / "packages/core/src/rtk_core/__init__.py").read_text()
    found = re.search(r'(?m)^__version__ = "([^"]+)"', source)
    if not found:
        raise ValueError("rtk_core has no __version__")
    return found.group(1)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: release_notes.py vX.Y.Z", file=sys.stderr)
        return 2
    try:
        print(notes(argv[0], (ROOT / "CHANGELOG.md").read_text(), package_version()))
    except ValueError as e:
        print(f"release notes: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
