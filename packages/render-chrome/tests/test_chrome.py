"""rtk-render-chrome: a one-page PDF and a PNG from the classic page (needs Chrome)."""

import shutil
from pathlib import Path

import pytest

from rtk_render_chrome import CHROME, Pdf, Png

PAGE = "<!doctype html><html><body><h1>Jane Doe</h1><p>One short page.</p></body></html>"

pytestmark = pytest.mark.skipif(
    not Path(CHROME).exists() or not shutil.which("qlmanage"), reason="needs Google Chrome and macOS qlmanage"
)


@pytest.mark.slow
def test_pdf_and_png(tmp_path):
    html = tmp_path / "r.html"
    html.write_text(PAGE)
    note = Pdf(None, {}).render(None, html, tmp_path / "r.pdf")
    assert note == {"note": "1 page", "pages": 1} and (tmp_path / "r.pdf").stat().st_size > 500
    Png(None, {}).render(None, html, tmp_path / "r.png")
    assert (tmp_path / "r.png").stat().st_size > 500
