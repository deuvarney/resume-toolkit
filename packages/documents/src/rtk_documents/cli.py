"""resume-render / resume-lint: render a resume or cover letter .txt with the
format, renderers and linters set in the documents section of user/toolkit.toml.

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

from . import rules as profiles
from . import sent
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


def lint(ctx, docs, doc, fmt, names=None, profile=None):
    rules = profile["rules"] if profile else {}
    if not isinstance(doc, Resume):
        return profiles.letter_issues(doc, rules) if profile else []
    if profile:
        fmt.settings = {**fmt.settings, **rules}
    issues = []
    for name in names if names is not None else docs["linters"]:
        linter = create("linter", name, ctx)
        if name == "wording":
            linter.settings.update({k: rules[k] for k in ("banned", "shared_credit", "no_first_person") if k in rules})
        issues += linter.lint(doc, fmt)
    return issues


def print_lint(doc, fmt, issues, out=None):
    out = out or sys.stdout  # looked up per call, so redirection works
    if isinstance(doc, Resume):
        print("lengths (chars / budget):", file=out)
        for where, n, limit in lengths(doc, fmt):
            print(f"  {'OVER ' if limit and n > limit else '     '}{where:<34} {n:>5} / {limit or '-'}", file=out)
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
    ap.add_argument("--rules", help="resume profile to follow (default: the one chosen for this document)")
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
        profile = profiles.resolve(ctx, args.txt, kind, args.rules)
    except (PluginError, profiles.RulesError) as e:
        sys.exit(f"resume-render: {e}")
    out_dir = (args.out_dir or args.txt.parent).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.txt.stem
    if out_dir == args.txt.resolve().parent:
        outputs = [out_dir / f"{stem}.{r.extension}" for r in renderers]
        try:
            day = sent.marked(ctx.paths.home, args.txt)
        except ValueError as e:
            sys.exit(f"resume-render: {e}")
        if day and (there := [p.name for p in outputs if p.exists()]):
            sys.exit(f"resume-render: marked as sent on {day}, so {', '.join(there)} stays as it is. Render a copy.")
    page = profiles.styled(fmt.build_html(doc), profile)
    allowed = profile["rules"].get("pages", 1) if profile else 1
    if profile:
        print(f"rules: {profile['id']} — {profile['source_label']}")
    html_path = out_dir / f"{stem}.html"
    tmp = None
    if not any(r.name == "html" for r in renderers):  # PDF/PNG still need the page on disk
        tmp = tempfile.TemporaryDirectory()
        html_path = Path(tmp.name) / f"{stem}.html"
    html_path.write_text(page)
    fits = True
    for r in renderers:
        out = html_path if r.name == "html" else out_dir / f"{stem}.{r.extension}"
        note = r.render(doc, html_path, out)
        if isinstance(note, dict):
            fits = fits and note.get("pages", 1) <= allowed
            note = note.get("note")
        print(f"{out}" + (f"  ({note})" if note else ""))
    if tmp:
        tmp.cleanup()
    issues = [] if args.no_lint else lint(ctx, docs, doc, fmt, profile=profile)
    if not args.no_lint:
        print_lint(doc, fmt, issues)
    if not fits:
        print("NOT ONE PAGE" if allowed == 1 else f"MORE THAN {allowed} PAGES", "— trim content", file=sys.stderr)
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
    ap.add_argument("--rules", help="resume profile to follow (default: the one chosen for this document)")
    args = ap.parse_args(argv)
    ctx, docs = context()
    kind, doc = load(args.txt)
    if kind != "resume":
        sys.exit("resume-lint checks resumes; this looks like a cover letter")
    fmt = create("format", args.format or docs["resume_format"], ctx)
    try:
        profile = profiles.resolve(ctx, args.txt, kind, args.rules)
    except profiles.RulesError as e:
        sys.exit(f"resume-lint: {e}")
    if profile:
        print(f"rules: {profile['id']} — {profile['source_label']}")
    issues = lint(ctx, docs, doc, fmt, profile=profile)
    print_lint(doc, fmt, issues)
    return 1 if any(i.level == "error" for i in issues) else 0


def rules_main(argv=None):
    """List resume and cover letter profiles, show one, or choose one for a document."""
    ap = argparse.ArgumentParser(prog="resume-rules", formatter_class=help_formatter(), description=rules_main.__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="every profile and where it comes from")
    sub.add_parser("show", help="one profile's rules and design").add_argument("id")
    use = sub.add_parser("use", help="choose a profile for a document")
    use.add_argument("document", help="path under the home folder, e.g. tailored/Acme/Resume_Acme.txt")
    use.add_argument("id", nargs="?", default="", help="leave out to go back to your settings")
    args = ap.parse_args(argv)
    ctx, _ = context()
    found, problems = profiles.catalog(ctx)
    for problem in problems:
        print(f"left out: {problem}", file=sys.stderr)
    if args.cmd == "list":
        for pid, p in found.items():
            print(f"{pid:<34} {p['doc_type']:<7} {p['name']}  [{p['source_label']}]")
    elif args.cmd == "show":
        p = found.get(args.id) or sys.exit(f"no rules called {args.id!r}")
        print(f"{p['name']} ({p['id']}, from {p['source_label']})\n{p['description']}")
        for table in ("rules", "design"):
            for key, value in p[table].items():
                print(f"  {table}.{key} = {value}")
    else:
        try:
            profiles.assign(ctx, args.document, args.id)
        except profiles.RulesError as e:
            sys.exit(f"resume-rules: {e}")
        print(f"{args.document}: {args.id or 'your settings'}")
    return 0


if __name__ == "__main__":
    sys.exit(render_main())
