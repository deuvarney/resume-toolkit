"""Renderers: PDF (headless Google Chrome) and a PNG preview of page 1 (macOS
Quick Look). The PDF renderer reports the page count; resume-render exits 2
when it isn't exactly one.

    [plugins.pdf]
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from rtk_core.api import Renderer
from rtk_core.plugins import PluginError

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def chrome(binary, args, wait_for, timeout=45, tries=2):
    """Run headless Chrome; it can linger after finishing, so wait for the output then stop it. On a busy
    machine Chrome sometimes produces nothing in time, so it gets one more go."""
    for left in range(tries - 1, -1, -1):
        run_chrome(binary, args, wait_for, timeout)
        if wait_for.exists():
            return
        if not left:
            raise PluginError(f"Chrome did not produce {wait_for}")


def run_chrome(binary, args, wait_for, timeout):
    profile = tempfile.mkdtemp(prefix="resume-render-")  # throwaway Chrome profile, removed below
    p = subprocess.Popen(
        [binary, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}"] + args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    start, last = time.time(), -1
    while time.time() - start < timeout:
        if wait_for.exists() and wait_for.stat().st_size > 0:
            size = wait_for.stat().st_size
            if size == last:
                break
            last = size
        if p.poll() is not None and wait_for.exists():
            break
        time.sleep(0.5)
    p.kill()
    p.wait()
    shutil.rmtree(profile, ignore_errors=True)


def page_count(pdf):
    js = (
        'ObjC.import("PDFKit"); function run(a){return $.PDFDocument.alloc.initWithURL('
        "$.NSURL.fileURLWithPath(a[0])).pageCount}"
    )
    return int(subprocess.check_output(["osascript", "-l", "JavaScript", "-e", js, str(pdf)]).strip())


class Pdf(Renderer):
    settings_help = {
        "chrome": "Path to the Google Chrome program used to print PDFs. Change it if Chrome is installed somewhere else.",
    }
    name = "pdf"
    extension = "pdf"
    description = "PDF via headless Google Chrome, with the page count"
    defaults = {"chrome": CHROME}

    def render(self, doc, html_path, out_path):
        if not Path(self.settings["chrome"]).exists():
            raise PluginError(f"Google Chrome not found at {self.settings['chrome']} ([plugins.pdf] chrome)")
        out_path.unlink(missing_ok=True)
        chrome(
            self.settings["chrome"],
            ["--no-pdf-header-footer", f"--print-to-pdf={out_path}", html_path.as_uri()],
            out_path,
        )
        pages = page_count(out_path)
        return {"note": f"{pages} page{'s' if pages != 1 else ''}", "pages": pages}


class Png(Renderer):
    name = "png"
    extension = "png"
    description = "PNG preview of page 1 (macOS Quick Look; makes a PDF first if needed)"

    def render(self, doc, html_path, out_path):
        pdf = out_path.with_suffix(".pdf")
        tmp = None
        if not pdf.exists() or pdf.stat().st_mtime < html_path.stat().st_mtime:
            tmp = tempfile.TemporaryDirectory()
            pdf = Path(tmp.name) / (out_path.stem + ".pdf")
            Pdf(self.ctx, self.ctx.config.plugin_settings("pdf") if self.ctx and self.ctx.config else {}).render(
                doc, html_path, pdf
            )
        subprocess.run(
            ["qlmanage", "-t", "-s", "1100", "-o", str(out_path.parent), str(pdf)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        ql = out_path.parent / f"{pdf.name}.png"
        if ql.exists():
            ql.replace(out_path)
        if tmp:
            tmp.cleanup()
