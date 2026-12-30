"""The release workflow's notes come from the changelog, and only when the tag, version and changelog agree."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("release_notes", ROOT / "scripts/release_notes.py")
release_notes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release_notes)

LOG = """# Changelog

## Unreleased

## 1.2.0 (2030-01-02)

- **New thing**: it does more.

## 1.1.0

- Older.
"""


def test_only_that_versions_section():
    assert release_notes.notes("v1.2.0", LOG, "1.2.0") == "- **New thing**: it does more."
    assert release_notes.notes("v1.1.0", LOG, "1.1.0") == "- Older."


@pytest.mark.parametrize(
    ("tag", "log", "version", "why"),
    [
        ("v1.3.0", LOG, "1.2.0", "doesn't match"),
        ("v1.3.0", LOG, "1.3.0", "has no"),
        ("v1.2.0", "## 1.2.0\n\n## 1.1.0\n- Older.\n", "1.2.0", "is empty"),
    ],
)
def test_a_release_that_does_not_add_up_is_refused(tag, log, version, why):
    with pytest.raises(ValueError, match=why):
        release_notes.notes(tag, log, version)


def test_the_current_version_has_notes():
    version = release_notes.package_version()
    assert release_notes.notes(f"v{version}", (ROOT / "CHANGELOG.md").read_text(), version)
