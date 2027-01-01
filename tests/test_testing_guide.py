"""The testing guide (docs/new-version-testing.md, docs/testing/) and the feature docs (docs/features/) keep up
with the code."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "docs" / "new-version-testing.md"
FEATURES = sorted((ROOT / "docs" / "features").glob("*.md"))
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
    index = INDEX.read_text()
    for guide in GUIDES:
        assert f"(testing/{guide.name})" in index, f"{guide.name} is not listed in docs/new-version-testing.md"
    for page in [INDEX, ROOT / "docs" / "using-the-pages.md", *GUIDES, *FEATURES]:
        for link in re.findall(r"\]\((?!https?:)([^)#]+)", page.read_text()):
            assert (page.parent / link).exists(), f"{page.name}: broken link {link}"


def test_every_feature_has_a_description_and_a_testing_guide():
    assert {p.name for p in FEATURES} == {p.name for p in GUIDES}
    index = (ROOT / "docs" / "using-the-pages.md").read_text()
    for feature in FEATURES:
        assert f"(features/{feature.name})" in index, f"{feature.name} is not listed in docs/using-the-pages.md"


def test_every_step_says_what_automates_it_and_those_tests_exist():
    tests = {}
    for path in [*ROOT.glob("tests/test_*.py"), *ROOT.glob("packages/*/tests/test_*.py")]:
        tests.setdefault(path.stem.removeprefix("test_"), set()).update(
            re.findall(r"(?m)^def test_(\w+)", path.read_text())
        )
    for guide in GUIDES:
        for row in re.findall(r"(?m)^\| \d+ \|.*\|$", guide.read_text()):
            by = row.rstrip(" |").rsplit("|", 1)[1].strip()
            named = re.findall(r"`(\w+)::(\w+)`", by)
            assert by == "manual" or named, f"{guide.name}: say what automates this step, or manual: {row}"
            for module, test in named:
                assert test in tests.get(module, ()), f"{guide.name}: no test {module}::{test}"
