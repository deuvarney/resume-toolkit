"""Every released version has plain-language highlights for the "What's new" dialog (#166)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "packages" / "outputs" / "src" / "rtk_outputs" / "whats-new.js"
FIRST_WITH_HIGHLIGHTS = (0, 0, 2)


def numbers(version):
    return tuple(int(n) for n in version.split("."))


def test_released_versions_have_highlights():
    highlighted = [numbers(v) for v in re.findall(r'\{version: "([\d.]+)"', JS.read_text())]
    released = [numbers(v) for v in re.findall(r"^## (\d+\.\d+\.\d+)", (ROOT / "CHANGELOG.md").read_text(), re.M)]
    missing = [v for v in released if v >= FIRST_WITH_HIGHLIGHTS and v not in highlighted]
    assert not missing, f"add highlights to whats-new.js for {missing}"
    assert highlighted == sorted(highlighted, reverse=True), "newest first"
