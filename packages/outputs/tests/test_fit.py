"""The editor's "fits on one page" readout against what Chrome actually prints, in every layout.
The documents are made long enough that some layouts fit them on one page and some don't."""

import json
import os
import re
from pathlib import Path

from rtk_core.api import Context
from rtk_core.paths import Paths
from rtk_documents import rules
from rtk_format_classic import build as build_resume
from rtk_format_classic import build_letter
from rtk_render_chrome import chrome

ROOT = Path(__file__).resolve().parents[3]
FORMAT = ROOT / "packages/format-classic/src/rtk_format_classic"
CONTROLS = ROOT / "packages/outputs/src/rtk_outputs/controls.js"
D = "2026-01-05"


def long_resume(extra):
    role = [
        "➢ Rebuilt an internal reporting screen so that support could answer customer questions themselves."
    ] * extra
    sections = {
        "SUMMARY": ["Engineer who builds web products end to end, from the front end to the services behind it."] * 3,
        "EXPERIENCE": ["Acme | Remote - Engineer", "MARCH 2022 - CURRENT", *role],
        "SKILLS": ["➢ Frontend: React | TypeScript | JavaScript", "➢ Backend: Node.js | Python"] * 3,
        "EDUCATION": ["Example State University - BS Computer Science"],
    }
    return build_resume("Jane Doe", "Engineer", "(555) 010-0199 | jane.doe@example.com", sections)


def long_letter(paragraphs):
    body = [["I build web products end to end and like the problems that your team describes. " * 4]] * paragraphs
    blocks = [["Jane Doe", "(555) 010-0199 | jane.doe@example.com"], ["5th January 2026"], ["Hiring Manager", "Acme"]]
    return build_letter(blocks + body + [["Sincerely,", "Jane Doe"]])[1]


def test_the_fit_readout_agrees_with_the_printed_pdf(run_page, chrome_binary, tmp_path):
    ctx = Context(Paths(home=tmp_path, repo=ROOT))
    made = {}
    for kind, template, content in (("resume", "resume", long_resume(27)), ("letter", "letter", long_letter(6))):
        page = (FORMAT / f"{template}.html").read_text().replace("{{TITLE}}", "x").replace("{{CONTENT}}", content)
        for layout in rules.layouts(ctx, kind):
            css = rules.design_css(layout["design"], kind)
            made[layout["id"]] = page.replace("</head>", f"<style>{css}</style></head>")
    printed = {}
    sandbox = ["--no-sandbox"] if os.environ.get("CI") else []  # CI's Linux has no user namespaces for it
    for i, (name, html) in enumerate(made.items()):
        source, pdf = tmp_path / f"{i}.html", tmp_path / f"{i}.pdf"
        source.write_text(html)
        chrome(chrome_binary, [*sandbox, "--no-pdf-header-footer", f"--print-to-pdf={pdf}", source.as_uri()], pdf)
        printed[name] = len(re.findall(rb"/Type\s*/Page\b", pdf.read_bytes())) == 1
    # the frame gets the page without its scripts, as the server and the demo hand it over (they never run there)
    shown = {name: re.sub(r"(?s)<script.*?</script>", "", html) for name, html in made.items()}
    measured = run_page(
        {D: []},
        f"(0, eval)({json.dumps(CONTROLS.read_text())}); const made = {json.dumps(shown)};"
        + """
        const out = {};
        for (const [name, html] of Object.entries(made)) {
          const frame = document.createElement('iframe');
          frame.sandbox = 'allow-same-origin';
          frame.style.width = '900px';
          document.body.append(frame);
          await new Promise(done => window.RTKUI.pagePreview(frame, html, got => { out[name] = got.spare >= 0; done(); }));
          frame.remove();
        }
        return out;
        """,
        ready="#main",
        hash=D,
        timeout=120,
    )
    assert measured == printed
    assert set(printed.values()) == {True, False}, "the documents should fit in some layouts only"
