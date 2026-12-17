"""resume-render / resume-lint: render a resume or cover letter .txt with the
format, renderers and linters set in [documents] of user/toolkit.toml.

    uv run resume-render user/tailored/Acme/Resume_Acme.txt        # -> .html .pdf .png .md next to it
    uv run resume-render letter.txt -o /tmp/out --renderers html,pdf,docx
    uv run resume-lint user/tailored/Acme/Resume_Acme.txt          # check only

resume-render exits 2 when the PDF isn't exactly one page, 1 on lint errors
(the files are still written), 0 otherwise.
"""

import argparse
import sys
import tempfile
from pathlib import Path

from rtk_core.api import Context, Resume
from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_core.plugins import PluginError, create
from rtk_core.util import help_formatter

from .linters import lengths
from .parse import is_cover_letter, parse_letter, parse_resume

DEFAULTS = {
    "resume_format": "classic",
    "letter_format": "classic_letter",
    "renderers": ["html", "pdf", "png", "markdown"],
    "linters": ["structure", "length", "wording", "opening_verbs", "tails"],
}


def context():
    paths = Paths()
    cfg = Config.load(paths.config) if paths.config.exists() else None
    return Context(paths, cfg), {**DEFAULTS, **(cfg.section("documents") if cfg else {})}


def load(txt):
    text = txt.read_text()
    if is_cover_letter(txt, text):
        return "letter", parse_letter(text)
    return "resume", parse_resume(text)


def lint(ctx, docs, doc, fmt, names=None):
    if not isinstance(doc, Resume):
        return []
    issues = []
    for name in names if names is not None else docs["linters"]:
        issues += create("linter", name, ctx).lint(doc, fmt)
    return issues


def print_lint(doc, fmt, issues, out=None):
    out = out or sys.stdout  # looked up per call, so redirection works
    if isinstance(doc, Resume):
        print("lengths (chars / budget):", file=out)
        for where, n, limit in lengths(doc, fmt):
            print(f"  {'OVER ' if n > limit else '     '}{where:<34} {n:>5} / {limit}", file=out)
    for i in issues:
        print(f"{i.level.upper():5} [{i.rule}] {i.where}: {i.message}", file=out)
    if isinstance(doc, Resume) and not issues:
        print("lint: no issues", file=out)


def render_main(argv=None):
    """Render a resume or cover letter .txt with your format and renderers, then run the resume checker."""
    ap = argparse.ArgumentParser(
        prog="resume-render", formatter_class=help_formatter(), description=__doc__.split("\n\n")[0]
    )
    ap.add_argument("txt", type=Path)
    ap.add_argument("-o", "--out-dir", type=Path, help="default: next to the .txt")
    ap.add_argument("--format", help="format plugin (default: [documents] resume_format / letter_format)")
    ap.add_argument("--renderers", help="comma-separated renderer plugins (default: [documents] renderers)")
    ap.add_argument("--no-lint", action="store_true", help="skip the resume checks")
    args = ap.parse_args(argv)
    ctx, docs = context()
    kind, doc = load(args.txt)
    try:
        fmt = create("format", args.format or docs[f"{kind}_format"], ctx)
        if fmt.doc_type != kind:
            sys.exit(f"format {fmt.name!r} is for {fmt.doc_type}s, but {args.txt.name} is a {kind}")
        names = args.renderers.split(",") if args.renderers else docs["renderers"]
        renderers = [create("renderer", n.strip(), ctx) for n in names]
    except PluginError as e:
        sys.exit(f"resume-render: {e}")
    out_dir = (args.out_dir or args.txt.parent).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.txt.stem
    page = fmt.build_html(doc)
    html_path = out_dir / f"{stem}.html"
    tmp = None
    if not any(r.name == "html" for r in renderers):  # PDF/PNG still need the page on disk
        tmp = tempfile.TemporaryDirectory()
        html_path = Path(tmp.name) / f"{stem}.html"
    html_path.write_text(page)
    one_page = True
    for r in renderers:
        out = html_path if r.name == "html" else out_dir / f"{stem}.{r.extension}"
        note = r.render(doc, html_path, out)
        if isinstance(note, dict):
            one_page = one_page and note.get("pages", 1) == 1
            note = note.get("note")
        print(f"{out}" + (f"  ({note})" if note else ""))
    if tmp:
        tmp.cleanup()
    issues = [] if args.no_lint else lint(ctx, docs, doc, fmt)
    if not args.no_lint:
        print_lint(doc, fmt, issues)
    if not one_page:
        print("NOT ONE PAGE — trim content (see CLAUDE.md hard rule 2)", file=sys.stderr)
        return 2
    return 1 if any(i.level == "error" for i in issues) else 0


def lint_main(argv=None):
    """Check a resume .txt against its format's rules and print every section's length against its budget."""
    ap = argparse.ArgumentParser(
        prog="resume-lint",
        formatter_class=help_formatter(),
        description="Check a resume .txt against its format's rules (CLAUDE.md hard rules).",
    )
    ap.add_argument("txt", type=Path)
    ap.add_argument("--format", help="format plugin whose budgets to use")
    args = ap.parse_args(argv)
    ctx, docs = context()
    kind, doc = load(args.txt)
    if kind != "resume":
        sys.exit("resume-lint checks resumes; this looks like a cover letter")
    fmt = create("format", args.format or docs["resume_format"], ctx)
    issues = lint(ctx, docs, doc, fmt)
    print_lint(doc, fmt, issues)
    return 1 if any(i.level == "error" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(render_main())
