"""The testing guide (docs/testing.md and docs/testing/) keeps up with the code."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = sorted((ROOT / "docs" / "testing").glob("*.md"))
NAMED = re.compile(r"(?:packages|tests|scripts|demo|examples)/[A-Za-z0-9_./*-]*")


def named():
    return {path.rstrip("./") for guide in GUIDES for path in NAMED.findall(guide.read_text())}


def test_every_test_file_is_in_a_guide():
    tests = [*ROOT.glob("tests/test_*.py"), *ROOT.glob("packages/*/tests/test_*.py")]
    listed = named()
    missing = [
        str(t.relative_to(ROOT))
        for t in tests
        if not {str(t.relative_to(ROOT)), str(t.parent.relative_to(ROOT))} & listed
    ]
    assert not missing, f"add these to a guide in docs/testing/: {sorted(missing)}"


def test_every_path_a_guide_names_exists():
    gone = sorted(p for p in named() if not (any(ROOT.glob(p)) if "*" in p else (ROOT / p).exists()))
    assert not gone, f"the testing guide names files that are gone: {gone}"


def test_every_guide_is_listed_and_its_links_work():
    index = (ROOT / "docs" / "testing.md").read_text()
    for guide in GUIDES:
        assert f"(testing/{guide.name})" in index, f"{guide.name} is not listed in docs/testing.md"
    for page in [ROOT / "docs" / "testing.md", *GUIDES]:
        for link in re.findall(r"\]\((?!https?:)([^)#]+)", page.read_text()):
            assert (page.parent / link).exists(), f"{page.name}: broken link {link}"
