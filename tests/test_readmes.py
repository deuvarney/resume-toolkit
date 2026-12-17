"""Every package has a README: a hand-written introduction, then a reference
section generated from the code (plugins, settings and defaults, commands). If
this fails, run `uv run toolkit readmes` and commit the result."""

import tomllib
from pathlib import Path

import pytest

from rtk_core.readme import START, packages, update_all

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("pkg", packages(ROOT), ids=lambda p: p.name)
def test_readme_exists_with_an_introduction(pkg):
    readme = pkg / "README.md"
    assert readme.exists(), f"{pkg.name} has no README.md"
    intro = readme.read_text().split(START, 1)[0]
    assert len(intro.split()) >= 25, f"{pkg.name}/README.md needs a hand-written introduction above the generated part"
    meta = tomllib.loads((pkg / "pyproject.toml").read_text())["project"]
    assert meta.get("readme") == "README.md", f'{pkg.name}/pyproject.toml should say readme = "README.md"'


def test_generated_parts_are_current():
    stale = update_all(ROOT, check=True)
    assert not stale, "out of date (run: uv run toolkit readmes): " + ", ".join(str(p.relative_to(ROOT)) for p in stale)
