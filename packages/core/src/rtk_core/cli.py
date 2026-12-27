"""`toolkit`: see what's installed, check the config, set up a new user.

uv run toolkit plugins            installed plugins, by kind, with versions
uv run toolkit check              validate user/toolkit.toml and every profile
uv run toolkit init               copy the samples into user/ (never overwrites)
uv run toolkit version            package, plugin API and config versions
uv run toolkit migrate <old.toml> upgrade an older config into user/toolkit.toml
uv run toolkit readmes            regenerate the reference part of every package README
uv run toolkit changelog          pending changelog entries (changes/*.md); --collect, --check BASE
"""

import argparse
import difflib
import shutil
import sys
from pathlib import Path

from . import CONFIG_VERSION, PLUGIN_API, SUPPORTED_PLUGIN_APIS, __version__
from .api import Context
from .config import PIPELINE_KEYS, Config, ConfigError
from .paths import Paths
from .plugins import KINDS, PluginError, available, create, describe, plugin_class
from .util import help_formatter

KIND_OF = {"sources": "source", "checks": "check", "scorers": "scorer", "outputs": "output"}


def cmd_plugins(paths):
    rows = describe()
    for kind in KINDS:
        mine = [r for r in rows if r[0] == kind]
        if not mine:
            continue
        print(f"{kind}s:")
        for _, name, dist, version, api, desc in mine:
            print(f"  {name:<18} {desc}  [{dist} {version}, api {api}]")
            if kind == "source":
                try:
                    terms = getattr(plugin_class(kind, name), "terms", "")
                except PluginError:
                    terms = ""
                print(f"  {'':<18} terms: {terms or '(not stated)'}")
    return 0


# Keys any plugin's section may hold whatever its defaults: a source's own filters.
COMMON_SETTINGS = {"filters"}


def installed_classes():
    """{plugin name: [its classes]} for every installed plugin (one name may have several kinds)."""
    classes: dict[str, list] = {}
    for kind, name in available():
        try:
            classes.setdefault(name, []).append(plugin_class(kind, name))
        except PluginError:
            continue
    return classes


def plugin_sections(cfg):
    """(where, plugin name, settings) for [plugins.<name>] and each profile's own plugin settings."""
    sections = [(f"plugins.{n}", n, sec) for n, sec in sorted((cfg.data.get("plugins") or {}).items())]
    for prof, body in sorted(cfg.profiles.items()):
        for n, sec in sorted(((body or {}).get("plugins") or {}).items()):
            sections.append((f"profiles.{prof}.plugins.{n}", n, sec))
    return sections


def setting_warnings(cfg):
    """[plugins.<name>] keys that no installed plugin of that name declares in its
    `defaults` (or in `extra_settings` / `settings_schema`, for optional keys without
    a default). A typo there does nothing, silently; these are warnings, not problems."""
    classes = installed_classes()
    out = []
    for where, name, section in plugin_sections(cfg):
        if not isinstance(section, dict):
            continue
        if name not in classes:
            out.append(f"[{where}]: no installed plugin is named {name!r}, so these settings are unused")
            continue
        known = set(COMMON_SETTINGS)
        for cls in classes[name]:
            known |= set(cls.defaults) | set(getattr(cls, "extra_settings", ()))
            known |= set(getattr(cls, "settings_schema", None) or {})
        for key in section:
            if key not in known:
                close = difflib.get_close_matches(key, sorted(known), n=1)
                hint = f"; did you mean {close[0]!r}?" if close else ""
                out.append(f"[{where}] {key}: not a setting of {name!r}, so it does nothing{hint}")
    return out


def type_problems(cfg):
    """Settings whose value doesn't fit the type, range or choices a plugin declares
    in its `settings_schema` (rtk_core.schema); undeclared settings aren't checked."""
    from .schema import settings_problems

    classes = installed_classes()
    out = []
    for where, name, section in plugin_sections(cfg):
        if isinstance(section, dict):
            for cls in classes.get(name, []):
                out += settings_problems(cls, section, where)
    return out


def check_config(paths):
    """Problems with user/toolkit.toml, as a list of strings (empty: fine)."""
    problems = []
    try:
        cfg = Config.load(paths.config, paths.shown(paths.examples / "user" / "toolkit.toml"))
    except ConfigError as e:
        return [str(e)]
    ctx = Context(paths, cfg)
    names: dict[str, list[str]] = {}
    for kind, name, *_ in describe():
        names.setdefault(name, []).append(kind)
    for name, kinds in names.items():
        if len(kinds) > 1:
            problems.append(
                f"plugin name {name!r} is used by several kinds ({', '.join(kinds)}); "
                f"[plugins.{name}] would be ambiguous"
            )
    for pname in cfg.profiles:
        try:
            prof = cfg.profile(pname)
        except ConfigError as e:
            problems.append(str(e))
            continue
        for name in prof.get("sources", []):
            try:
                cfg.filters(prof, cfg.plugin_settings(name))
            except ValueError as e:
                problems.append(f"profile {pname!r}, source {name!r}: {e}")
        for key in PIPELINE_KEYS:
            for name in prof.get(key, []):
                try:
                    create(KIND_OF[key], name, ctx)
                except (PluginError, ConfigError) as e:
                    problems.append(f"profile {pname!r}: {e}")
                except Exception as e:  # a plugin's own setting check
                    problems.append(f"profile {pname!r}, plugin {name!r}: {e}")
    problems += type_problems(cfg)
    docs = cfg.section("documents")
    for key, kind in (("resume_format", "format"), ("letter_format", "format")):
        if docs.get(key):
            try:
                create(kind, docs[key], ctx)
            except Exception as e:
                problems.append(f"[documents] {key}: {e}")
    for key, kind in (("renderers", "renderer"), ("linters", "linter")):
        for name in docs.get(key, []):
            try:
                create(kind, name, ctx)
            except Exception as e:
                problems.append(f"[documents] {key}: {e}")
    return problems


def cmd_check(paths):
    problems = check_config(paths)
    if problems:
        print(f"{paths.shown(paths.config)}: {len(problems)} problem(s)")
        for p in problems:
            print("  - " + p)
        return 1
    cfg = Config.load(paths.config)
    print(f"{paths.shown(paths.config)}: OK (config_version {cfg.data['config_version']})")
    for w in setting_warnings(cfg):
        print("  warning: " + w)
    for pname in cfg.profiles:
        prof = cfg.profile(pname)
        mark = " (default)" if pname == cfg.default_profile() else ""
        print(f"  profile {pname}{mark}: {prof.get('description', '')}")
        for key in PIPELINE_KEYS:
            print(f"    {key:<8} {', '.join(prof.get(key, [])) or '-'}")
    return 0


def cmd_init(paths):
    """Copy examples/user/* into the home folder and examples/CLAUDE.local.md to
    the repo root, skipping anything that already exists."""
    src = paths.examples / "user"
    copied: list[Path] = []
    kept: list[Path] = []
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        dest = paths.home / f.relative_to(src)
        (kept if dest.exists() else copied).append(dest)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    local = paths.repo / "CLAUDE.local.md"
    if not local.exists():
        shutil.copy2(paths.examples / "CLAUDE.local.md", local)
        copied.append(local)
    else:
        kept.append(local)
    print(f"copied {len(copied)} sample file(s), kept {len(kept)} existing one(s).")
    for c in copied:
        print(f"  + {paths.shown(c)}")
    print("Next: edit them (they describe a fictional user), then: uv run toolkit check")
    return 0


def cmd_migrate(paths, old_path):
    """Version 0 (the pre-plugin jobwatch_rules.toml) -> user/toolkit.toml."""
    import tomllib
    from pathlib import Path

    from . import migrate

    old_path = Path(old_path)
    if paths.config.exists():
        print(f"{paths.shown(paths.config)} already exists; not overwriting. Move it aside first.")
        return 1
    text = old_path.read_text()
    new = migrate.from_v0(tomllib.loads(text))
    log = migrate.changelog(text)
    header = (
        f"# Toolkit config (private). Migrated from {old_path.name} by `toolkit migrate`.\n"
        "# What each setting does: examples/user/toolkit.toml. Check it: uv run toolkit check\n#\n"
        "# ------------------------------------------------------------------- CHANGELOG\n"
        + log
        + "# YYYY-MM-DD  Migrated to toolkit.toml (config_version 1): one section per plugin.\n"
        "# ------------------------------------------------------------------------------\n"
    )
    paths.config.parent.mkdir(parents=True, exist_ok=True)
    paths.config.write_text(
        migrate.dump(new, header).replace("YYYY-MM-DD", __import__("datetime").date.today().isoformat())
    )
    Config.load(paths.config)  # round-trip check
    print(f"wrote {paths.shown(paths.config)} from {old_path}. Next: uv run toolkit check")
    return 0


def cmd_version(paths):
    print(
        f"resume-toolkit {__version__}: plugin API {PLUGIN_API} (supports {sorted(SUPPORTED_PLUGIN_APIS)}), "
        f"config_version {CONFIG_VERSION}, Python {sys.version.split()[0]}"
    )
    return 0


def cmd_changelog(paths, args):
    from . import changelog

    if args.check:
        problem = changelog.check(paths.repo, args.check)
        print(problem or "changelog: OK")
        return 1 if problem else 0
    if args.collect:
        n = changelog.collect(paths.repo)
        print(f"moved {n} fragment(s) into CHANGELOG.md")
        return 0
    text = changelog.pending(paths.repo)
    print(text.rstrip() if text else "no pending changelog fragments")
    return 0


def main(argv=None):
    """See installed plugins, check the config, set up a new user, migrate configs, regenerate READMEs."""
    ap = argparse.ArgumentParser(prog="toolkit", formatter_class=help_formatter(), description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, helptext in (
        ("plugins", "list installed plugins"),
        ("check", "validate user/toolkit.toml"),
        ("init", "copy the samples into place (never overwrites)"),
        ("version", "show versions"),
        ("readmes", "regenerate the reference part of every package README"),
    ):
        sub.add_parser(name, help=helptext)
    c = sub.add_parser("changelog", help="pending changelog fragments (changes/*.md)")
    c.add_argument("--collect", action="store_true", help="move them into CHANGELOG.md (release time)")
    c.add_argument("--check", metavar="BASE", help="fail if this branch changes packages/ without a fragment")
    m = sub.add_parser("migrate", help="upgrade an older config into user/toolkit.toml")
    m.add_argument("old", help="the old file, e.g. the pre-plugin jobwatch_rules.toml")
    args = ap.parse_args(argv)
    paths = Paths()
    if args.cmd == "migrate":
        return cmd_migrate(paths, args.old)
    if args.cmd == "changelog":
        return cmd_changelog(paths, args)
    if args.cmd == "readmes":
        from .readme import update_all

        changed = update_all(paths.repo)
        print(f"{len(changed)} README(s) updated" + "".join(f"\n  {paths.shown(c)}" for c in changed))
        return 0
    return {"plugins": cmd_plugins, "check": cmd_check, "init": cmd_init, "version": cmd_version}[args.cmd](paths)


if __name__ == "__main__":
    sys.exit(main())
