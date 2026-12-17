"""Package READMEs: a hand-written part, then a generated reference part.

Each packages/<dir>/README.md has, between the two markers below, a section
built from the code: the package's plugins (from its entry points), each
plugin's settings and defaults (from the class), its commands and its
dependencies. `uv run toolkit readmes` rewrites only that section; the text
above it is yours. tests/test_readmes.py fails when a README is out of date.
"""

import tomllib
from importlib import import_module
from pathlib import Path

START = "<!-- generated: uv run toolkit readmes (edit above this line, not below) -->"
END = "<!-- end generated -->"


def _load(target):
    mod, _, attr = target.partition(":")
    obj = import_module(mod)
    for part in attr.split("."):
        obj = getattr(obj, part)
    return obj


def _first_line(obj):
    doc = (getattr(obj, "__doc__", None) or "").strip()
    return doc.splitlines()[0] if doc else ""


def generated(pkg_dir):
    """The generated reference section for one package (markdown)."""
    from .migrate import dump

    meta = tomllib.loads((pkg_dir / "pyproject.toml").read_text())["project"]
    mod = next(p.name for p in (pkg_dir / "src").iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
    L = [
        "## Reference",
        "",
        f"- **Distribution:** `{meta['name']}` {meta['version']} · import `{mod}` · Python {meta.get('requires-python', '')}",
        "- **Depends on:** " + (", ".join(f"`{d}`" for d in meta.get("dependencies", [])) or "nothing"),
        f"- **Tests:** `uv run pytest packages/{pkg_dir.name}`",
        "",
    ]
    eps = meta.get("entry-points", {}).get("rtk.plugins", {})
    if eps:
        L += ["### Plugins", "", "| Plugin | What it does |", "|---|---|"]
        classes = {k: _load(v) for k, v in eps.items()}
        L += [f"| `{k}` | {c.description} |" for k, c in classes.items()]
        L.append("")
        for key, cls in classes.items():
            L += [f"#### `{key}`", ""]
            if cls.defaults:
                L += [
                    "Settings, with their defaults, in `user/toolkit.toml`:",
                    "",
                    "```toml",
                    dump({"plugins": {cls.name: cls.defaults}}).rstrip(),
                    "```",
                    "",
                ]
            else:
                L += [
                    f"No defaults: set `[plugins.{cls.name}]` in `user/toolkit.toml` "
                    "(every key is explained in `examples/user/toolkit.toml`).",
                    "",
                ]
    scripts = meta.get("scripts", {})
    if scripts:
        L += ["### Commands", ""]
        for name, target in scripts.items():
            line = _first_line(_load(target)) or target
            L.append(f"- `uv run {name}`: {line}")
        L.append("")
    return "\n".join(L).rstrip() + "\n"


def render(pkg_dir):
    """README text with the generated section brought up to date."""
    path = pkg_dir / "README.md"
    text = path.read_text() if path.exists() else f"# {pkg_dir.name}\n"
    head = text.split(START, 1)[0].rstrip() + "\n\n"
    return head + START + "\n\n" + generated(pkg_dir) + "\n" + END + "\n"


def packages(repo):
    return sorted(p for p in (Path(repo) / "packages").iterdir() if (p / "pyproject.toml").exists())


def update_all(repo, check=False):
    """Rewrite (or with check=True, just list) READMEs whose generated part is stale."""
    stale = []
    for pkg in packages(repo):
        new = render(pkg)
        path = pkg / "README.md"
        if not path.exists() or path.read_text() != new:
            stale.append(path)
            if not check:
                path.write_text(new)
    return stale
