"""Resume and cover letter profiles: where they come from, which one a document uses, and applying one.

A profile is data: {"rules": {...}, "design": {...}}, optionally extending another. Plugins of kind "rules"
supply shipped ones (`<plugin>/<slug>`); yours are TOML files in <home>/rules/ (`mine/<slug>`). The choice per
document is in <home>/rules/assigned.json. With none chosen, the format's settings apply as before.
"""

import json
import os
import re
import tomllib
from pathlib import Path
from typing import Any

from rtk_core.api import Context, Issue, Letter
from rtk_core.plugins import create, describe

MINE = "mine"
# key: (type, label). Types: int, float, bool, ints, strs, str, color, font, bullet, or a tuple of choices.
RESUME_RULES: dict[str, tuple[Any, str]] = {
    "pages": ("int", "Pages, at most"),
    "positions_max": ("int", "Positions, at most (0 = any)"),
    "bullets_per_role": ("ints", "Bullets per position, newest first"),
    "exact_bullets": ("bool", "Exactly that many bullets"),
    "bullet_chars": ("ints", "Characters per bullet, by position (0 = any)"),
    "one_line_chars": ("int", "Characters on one printed line"),
    "three_line_chars": ("int", "Characters for one three-line bullet"),
    "summary_chars": ("int", "Summary characters (0 = any)"),
    "skills_lines": ("int", "Skills lines"),
    "exact_skills_lines": ("bool", "Exactly that many skills lines"),
    "skills_per_line_max": ("int", "Skills per line, at most (0 = any)"),
    "skill_line_chars": ("int", "Characters per skills line (0 = any)"),
    "total_chars": ("int", "Characters in the whole resume (0 = any)"),
    "sections": ("strs", "Sections it must have"),
    "require_dates_caps": ("bool", "Dates in capitals"),
    "vary_opening_verbs": ("bool", "Each bullet opens with a different verb"),
    "no_first_person": ("bool", "No I, me or my"),
    "banned": ("strs", "Words to avoid"),
    "shared_credit": ("strs", "Phrases that share credit"),
    "tone": ("str", "Tone, for whoever writes it"),
    "guidance": ("str", "Other guidance"),
}
LETTER_RULES: dict[str, tuple[Any, str]] = {
    "pages": ("int", "Pages, at most"),
    "min_words": ("int", "Words, at least"),
    "max_words": ("int", "Words, at most"),
    "paragraphs_max": ("int", "Paragraphs, at most (0 = any)"),
    "bullets_min": ("int", "Bullets, at least"),
    "bullets_max": ("int", "Bullets, at most"),
    "no_first_person": ("bool", "No I, me or my"),
    "banned": ("strs", "Words to avoid"),
    "tone": ("str", "Tone, for whoever writes it"),
    "guidance": ("str", "Other guidance"),
    "shared_credit": ("strs", "Phrases that share credit"),
}
DESIGN: dict[str, tuple[Any, str]] = {
    "accent": ("color", "Accent color"),
    "font": ("font", "Font"),
    "body_size": ("float", "Body size (pt)"),
    "line_height": ("float", "Line height"),
    "name_size": ("float", "Name size (pt)"),
    "margin_side": ("float", "Side margins (inches)"),
    "margin_top": ("float", "Top margin (inches)"),
    "bullet": ("bullet", "Bullet mark"),
    "heading_style": (("small-caps", "uppercase", "plain"), "Section headings"),
    "top_rule": ("bool", "Line above the name"),
    "paper": (("letter", "a4"), "Paper"),
    "columns": (("one", "skills-right", "skills-left"), "Columns"),
    "order": (("standard", "skills-first", "education-first"), "Section order"),
    "header": (("left", "center", "right", "band"), "Name and contact"),
    "heading_mark": (("none", "rule", "bar"), "Heading decoration"),
    "section_space": ("float", "Space above each section (pt)"),
    "dates_side": (("below", "right"), "Dates"),
    "role_line": (("none", "line"), "Line beside each role"),
    "section_shade": ("bool", "Tint the skills and education"),
}
# settings that only the resume page has
RESUME_DESIGN = ("heading_style", "columns", "order", "dates_side", "role_line")
# the letter can also put its header in a column of its own
LETTER_HEADERS = ("left", "center", "right", "band", "side")
LETTER_CSS: dict[tuple[str, Any], str] = {
    ("header", "center"): "header{text-align:center}",
    ("header", "right"): "header{text-align:right}",
    (
        "header",
        "band",
    ): "header{background:var(--blue);padding:.14in .18in;margin:0 -.18in}header .name,header .contact,header .sep{color:#fff}",
    ("header", "side"): (
        "#content{display:grid;grid-template-columns:1.65in minmax(0,1fr);column-gap:.3in;align-content:start}"
        "#content>header{grid-column:1;grid-row:1/span 60}#content>:not(header){grid-column:2}"
        "header .contact{overflow-wrap:anywhere}header .sep{display:block;height:0;overflow:hidden}header .contact{font-size:9pt}"
    ),
    ("heading_mark", "rule"): "header{border-bottom:2px solid var(--blue);padding-bottom:8px}",
    ("heading_mark", "bar"): "header{border-left:4px solid var(--blue);padding-left:10px}",
}

# the columns and orders need the sections the classic resume marks
COLUMNS = (
    "#content{display:grid;grid-template-columns:%s;column-gap:.25in;align-content:start}"
    "#content>header,#content>.sec-summary{grid-column:1/-1}"
    "#content>.sec-experience{grid-column:%d;grid-row:3}"
    "#content>.sec-side{display:block!important;grid-column:%d;grid-row:3}"
    "#content li{padding-left:.18in}#content .sec-experience{min-width:0}"
)
LAYOUT_CSS = {
    ("columns", "skills-right"): COLUMNS % ("minmax(0,1fr) 2.1in", 1, 2),
    ("columns", "skills-left"): COLUMNS % ("2.1in minmax(0,1fr)", 2, 1),
    (
        "order",
        "skills-first",
    ): "#content{display:flex;flex-direction:column}.sec-experience{order:1}.sec-education{order:2}",
    (
        "order",
        "education-first",
    ): "#content{display:flex;flex-direction:column}.sec-experience{order:1}.sec-skills{order:2}",
    ("header", "center"): "header{text-align:center}",
    ("header", "right"): "header{text-align:right}",
    ("header", "band"): (
        "header{background:var(--blue);padding:.12in .15in;margin:0 -.15in}"
        "header h1,header h1 .role,header .sep,header .contact{color:#fff}"
    ),
    ("heading_mark", "rule"): "h2{border-bottom:1px solid var(--blue);padding-bottom:3px}",
    ("heading_mark", "bar"): "h2{border-left:4px solid var(--blue);padding-left:6px}",
    (
        "dates_side",
        "right",
    ): ".sec-experience .dates{float:right;margin:-15pt 0 0}.sec-experience ul{clear:both;padding-top:3px}",
    ("role_line", "line"): (
        ".sec-experience .role-head,.sec-experience .dates,.sec-experience ul{border-left:2px solid var(--blue);padding-left:.13in}"
        ".sec-experience .dates{margin:0;padding-bottom:4px}"
    ),
    (
        "section_shade",
        True,
    ): ".sec-skills,.sec-education{background:color-mix(in srgb,var(--blue) 10%,#fff);padding:0 .1in .05in}",
}
SIZES = {
    "body_size": (7, 14),
    "line_height": (1, 2),
    "name_size": (14, 44),
    "margin_side": (0.3, 1.5),
    "margin_top": (0.2, 1.5),
    "section_space": (2, 30),
}


class RulesError(Exception):
    """A profile that can't be used, or a value that doesn't fit."""


def specs(kind: str) -> dict[str, tuple[Any, str]]:
    return LETTER_RULES if kind == "letter" else RESUME_RULES


def _fits(key: str, kind: Any, v: Any) -> bool:
    whole = lambda x: isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 100_000  # noqa: E731
    if isinstance(kind, tuple):
        return v in kind
    if kind == "int":
        return whole(v)
    if kind == "bool":
        return isinstance(v, bool)
    if kind == "ints":
        return isinstance(v, list) and 0 < len(v) <= 20 and all(whole(x) for x in v)
    if kind == "strs":
        return isinstance(v, list) and len(v) <= 100 and all(isinstance(x, str) and len(x) <= 80 for x in v)
    if kind == "float":
        low, high = SIZES[key]
        return isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high
    if not isinstance(v, str):
        return False
    # design text goes into the page's CSS, so only plain values pass
    patterns = {"color": r"#[0-9a-fA-F]{6}", "font": r"[A-Za-z0-9 -]{1,60}", "bullet": r"""[^"'\\<>{}\n]{1,2}"""}
    return bool(re.fullmatch(patterns[kind], v)) if kind in patterns else len(v) <= 1000


def validate(kind: str, rules: Any, design: Any) -> None:
    checked = DESIGN if kind != "letter" else {**DESIGN, "header": design_specs(kind)["header"]}
    for table, data, known in (("rules", rules, specs(kind)), ("design", design, checked)):
        if not isinstance(data, dict):
            raise RulesError(f"{table} must be a table")
        for key, value in data.items():
            if key not in known:
                raise RulesError(f"unknown {table} setting {key!r}")
            if not _fits(key, known[key][0], value):
                raise RulesError(f"{key}: {value!r} is not a valid value")


def folder(ctx: Context) -> Path:
    return Path(ctx.paths.home) / "rules"


def _raw(ctx: Context) -> tuple[dict[str, dict[str, Any]], list[str]]:
    found: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for kind, name, dist, version, _, _ in describe():
        if kind != "rules":
            continue
        try:
            for p in create("rules", name, ctx).profiles():
                found[f"{name}/{p['slug']}"] = {
                    **p,
                    "source": name,
                    "source_label": f"{name.capitalize()} plugin ({dist} {version})",
                    "editable": False,
                }
        except Exception as e:  # a broken plugin shouldn't hide the others
            problems.append(f"rules plugin {name}: {e}")
    for path in sorted(folder(ctx).glob("*.toml")):
        try:
            data = tomllib.loads(path.read_text())
            found[f"{MINE}/{path.stem}"] = {
                **data,
                "source": MINE,
                "source_label": f"Yours (rules/{path.name})",
                "editable": True,
            }
        except (OSError, ValueError) as e:
            problems.append(f"rules/{path.name}: {e}")
    return found, problems


def catalog(ctx: Context) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """({id: profile with `extends` resolved}, problems with the ones left out)."""
    raw, problems = _raw(ctx)
    out: dict[str, dict[str, Any]] = {}
    for pid, p in raw.items():
        chain, seen, at = [], set(), pid
        while at and at in raw and at not in seen:
            seen.add(at)
            chain.append(raw[at])
            at = raw[at].get("extends", "")
        try:
            if at:
                raise RulesError(f"extends {at!r}, which " + ("loops" if at in seen else "isn't installed"))
            rules: dict[str, Any] = {}
            design: dict[str, Any] = {}
            for link in reversed(chain):
                rules.update(link.get("rules", {}))
                design.update(link.get("design", {}))
            doc_type = p.get("doc_type", "resume")
            validate(doc_type, rules, design)
        except RulesError as e:
            problems.append(f"{pid}: {e}")
            continue
        out[pid] = {
            "id": pid,
            "name": str(p.get("name") or pid),
            "doc_type": doc_type,
            "description": str(p.get("description", "")),
            "extends": p.get("extends", ""),
            "source": p["source"],
            "source_label": p["source_label"],
            "editable": p["editable"],
            "rules": rules,
            "design": design,
        }
    return out, problems


def assigned(ctx: Context) -> dict[str, str]:
    try:
        data = json.loads((folder(ctx) / "assigned.json").read_text())
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _replace(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def assign(ctx: Context, document: str, pid: str) -> None:
    """Use profile `pid` for the document (a path under the home folder); "" goes back to your settings."""
    data = assigned(ctx)
    if pid:
        if pid not in catalog(ctx)[0]:
            raise RulesError(f"no rules called {pid!r}")
        data[document] = pid
    else:
        data.pop(document, None)
    _replace(folder(ctx) / "assigned.json", json.dumps(data, indent=1, sort_keys=True) + "\n")


def resolve(ctx: Context, path: Path | None, kind: str, chosen: str | None = None) -> dict[str, Any] | None:
    """The profile for a document: `chosen`, else the one assigned to it, else [documents] rules / letter_rules."""
    pid = chosen
    if pid is None:
        key = ""
        if path is not None:
            full = path.resolve()
            home = Path(ctx.paths.home).resolve()
            key = full.relative_to(home).as_posix() if full.is_relative_to(home) else ""
        cfg = ctx.config.section("documents") if ctx.config else {}
        pid = assigned(ctx).get(key) or cfg.get("letter_rules" if kind == "letter" else "rules", "")
    if not pid:
        return None
    profile = catalog(ctx)[0].get(pid)
    if profile is None:
        raise RulesError(f"no rules called {pid!r} (see: resume-rules list)")
    if profile["doc_type"] != kind:
        raise RulesError(f"{pid!r} is for {profile['doc_type']}s, not this {kind}")
    return profile


def _value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    return repr(v)


def save(
    ctx: Context,
    name: str,
    base: str,
    rules: dict[str, Any],
    design: dict[str, Any],
    *,
    overwrite: bool = False,
    doc_type: str = "resume",
) -> str:
    """Save your own profile: `base` plus only what differs from it. Returns its id."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]
    if not slug:
        raise RulesError("give the rules a name")
    pid = f"{MINE}/{slug}"
    profiles = catalog(ctx)[0]
    path = folder(ctx) / f"{slug}.toml"
    if path.exists() and not overwrite:
        raise RulesError(f"you already have rules called {name!r}")
    parent = profiles.get(base) if base else None
    if parent:
        doc_type = parent["doc_type"]
    validate(doc_type, rules, design)
    description, extends, kept_rules, kept_design = "", base, dict(rules), dict(design)
    if base == pid and parent:  # changing your own: add to what the file already says
        old = tomllib.loads(path.read_text())
        extends, description = old.get("extends", ""), old.get("description", "")
        kept_rules = {**old.get("rules", {}), **rules}
        kept_design = {**old.get("design", {}), **design}
    elif parent:
        kept_rules = {k: v for k, v in rules.items() if parent["rules"].get(k) != v}
        kept_design = {k: v for k, v in design.items() if parent["design"].get(k) != v}
    lines = [
        f"name = {_value(name)}",
        f"doc_type = {_value(doc_type)}",
        f"description = {_value(description or 'Your rules')}",
    ]
    if extends:
        lines.append(f"extends = {_value(extends)}")
    for table, data in (("rules", kept_rules), ("design", kept_design)):
        if data:
            lines += ["", f"[{table}]"] + [f"{k} = {_value(v)}" for k, v in data.items()]
    _replace(path, "\n".join(lines) + "\n")
    return pid


TINT = "color-mix(in srgb,var(--blue) 10%,#fff)"


def _shade(side: str, pad: Any, column: str, clear: str) -> str:
    """Tint the whole height of the page beside a column, and keep the top rule out of it."""
    edge = f"calc({pad}in + {column})"
    other = "right" if side == "left" else "left"
    return (
        f".page{{background:linear-gradient(to {other},{TINT} {edge},#fff {edge})}}"
        f".page::before{{{side}:calc({pad}in + {clear})}}"
    )


def _sidebar(design: dict[str, Any]) -> str:
    """A shaded resume column: full height, with the name and summary in the main column."""
    side = "left" if design["columns"] == "skills-left" else "right"
    main = 2 if side == "left" else 1
    pad = design.get("margin_side", 0.95 if side == "left" else 0.6)
    return (
        _shade(side, pad, "2.22in", "2.35in")
        + f"#content>header,#content>.sec-summary{{grid-column:{main}}}"
        + "#content>.sec-side{grid-row:1/span 60}.sec-skills,.sec-education{background:none;padding:0}header .contact{font-size:9pt}"
    )


def design_css(design: dict[str, Any], kind: str = "resume") -> str:
    """CSS that changes the classic page to a profile's design. Values were checked by validate()."""
    css: list[str] = []
    if "accent" in design:
        css.append(f":root{{--blue:{design['accent']}}}")
    root = []
    if "font" in design:
        root.append(f'--font:"{design["font"]}",Arial,sans-serif')
    if "body_size" in design:
        root.append(f"--body:{design['body_size']}pt")
    if root:
        css.append("html:root,html.fallback{" + ";".join(root) + "}")
        if "font" in design:
            css.append("body{font-family:var(--font)}")
    if "line_height" in design:
        css.append(f"p,li{{line-height:{design['line_height']}}}")
    if "name_size" in design:
        css.append(f"h1,html.fallback h1,.name,.signname{{font-size:{design['name_size']}pt}}")
    if "margin_side" in design:
        m = design["margin_side"]
        css.append(f".page{{padding-left:{m}in;padding-right:{m}in}}.page::before{{left:{m}in;right:{m}in}}")
    if "margin_top" in design:
        m = design["margin_top"]
        css.append(f".page{{padding-top:{m}in}}.page::before{{top:{m}in}}")
    if "bullet" in design:
        pseudo = "marker" if kind == "letter" else "before"
        gap = "  " if kind == "letter" else ""
        css.append(f'li::{pseudo}{{content:"{design["bullet"]}{gap}"}}')
    style = design.get("heading_style")
    if style == "uppercase":
        css.append("h2{font-variant:normal;text-transform:uppercase;font-size:11.5pt}")
    elif style == "plain":
        css.append("h2{font-variant:normal}")
    if design.get("top_rule") is False:
        css.append(".page::before{display:none}header{padding-top:0}")
    if design.get("paper") == "a4":
        css.append("@page{size:A4}.page{width:210mm;height:297mm}@media print{.page{height:auto;min-height:297mm}}")
    if kind == "letter":
        if "margin_top" in design:  # keep the name clear of the rule, which moved with the margin
            css.append("header{padding-top:.2in}")
        if "section_space" in design:
            css.append(f"p,ul{{margin-bottom:{design['section_space']}pt}}header p{{margin-bottom:0}}")
        for key in ("header", "heading_mark"):
            css.append(LETTER_CSS.get((key, design.get(key)), ""))
        if design.get("top_rule") is False:
            css.append("header{padding-top:0}")
        if design.get("section_shade") and design.get("header") == "side":
            css.append(_shade("left", design.get("margin_side", 1), "1.8in", "1.95in"))
    else:
        if "section_space" in design:
            css.append(f"h2{{margin-top:{design['section_space']}pt}}")
        for key in ("columns", "order", "header", "heading_mark", "dates_side", "role_line", "section_shade"):
            # two columns place the sections themselves, so an order has nothing to do there
            if not (key == "order" and design.get("columns", "one") != "one"):
                css.append(LAYOUT_CSS.get((key, design.get(key)), ""))
        if design.get("section_shade") and design.get("columns", "one") != "one":
            css.append(_sidebar(design))
    return "".join(css)


def styled(html: str, profile: dict[str, Any] | None) -> str:
    css = design_css(profile["design"], profile.get("doc_type", "resume")) if profile else ""
    return html.replace("</head>", f"<style>{css}</style>\n</head>", 1) if css else html


def design_specs(kind: str) -> dict[str, tuple[Any, str]]:
    if kind != "letter":
        return dict(DESIGN)
    out = {k: v for k, v in DESIGN.items() if k not in RESUME_DESIGN}
    out["header"] = (LETTER_HEADERS, "Name and contact")
    out["heading_mark"] = (out["heading_mark"][0], "Header decoration")
    out["section_space"] = ("float", "Space between paragraphs (pt)")
    out["section_shade"] = ("bool", "Tint the side column")
    return out


def layouts(ctx: Context, doc_type: str = "resume") -> list[dict[str, Any]]:
    """Layouts of one kind of document that the rules plugins offer; one with a setting that doesn't fit is left out."""
    out = []
    for kind, name, _, _, _, _ in describe():
        if kind != "rules":
            continue
        try:
            for layout in create("rules", name, ctx).layouts():
                if layout.get("doc_type", "resume") != doc_type:
                    continue
                validate(doc_type, {}, layout["design"])
                out.append(
                    {
                        "id": f"{name}/{layout['slug']}",
                        "name": str(layout["name"]),
                        "description": str(layout.get("description", "")),
                        "design": dict(layout["design"]),
                    }
                )
        except Exception:  # a broken plugin shouldn't hide the others (catalog() reports it)
            continue
    return out


def letter_counts(letter: Letter) -> dict[str, int]:
    """Words, paragraphs and bullets of the letter's body (after the name, date and address blocks)."""
    bullet = re.compile(r"^[*●➢•-]\s+")
    body = [b for b in letter.blocks[3:] if not b[0].lower().startswith(("sincerely", "best", "regards", "thank you,"))]
    lines = [bullet.sub("", ln) for b in body for ln in b]
    return {
        "words": sum(len(ln.split()) for ln in lines),
        "paragraphs": sum(1 for b in body if not all(bullet.match(ln) for ln in b)),
        "bullets": sum(1 for b in body for ln in b if bullet.match(ln)),
    }


def letter_issues(letter: Letter, rules: dict[str, Any]) -> list[Issue]:
    counts, out = letter_counts(letter), []
    for key, low, high in (
        ("words", "min_words", "max_words"),
        ("paragraphs", "", "paragraphs_max"),
        ("bullets", "bullets_min", "bullets_max"),
    ):
        n = counts[key]
        if low in rules and n < rules[low]:
            out.append(Issue("error", "letter", key, f"{n} {key}, at least {rules[low]}"))
        if high in rules and n > rules[high] and not (key == "paragraphs" and not rules[high]):
            out.append(Issue("error", "letter", key, f"{n} {key}, at most {rules[high]}"))
    for word in [*rules.get("banned", []), *rules.get("shared_credit", [])]:
        if re.search(rf"(?i)\b{re.escape(word)}\b", letter.text):
            out.append(Issue("error", "letter", "wording", f"avoid {word!r}"))
    if rules.get("no_first_person") and re.search(r"\b(I|me|my|My)\b", letter.text):
        out.append(Issue("error", "letter", "wording", "first person (I, me, my)"))
    return out
