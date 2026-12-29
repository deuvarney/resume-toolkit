"""Plugin registry.

A plugin is a class (subclass of one of the bases in rtk_core.api) that a
package registers under the "rtk.plugins" entry-point group as "<kind>.<name>":

    [project.entry-points."rtk.plugins"]
    "source.mysite" = "my_package:MySite"

Installing or removing a package adds or removes its plugins; a profile in
user/toolkit.toml picks which ones a run uses.

**Local plugin folders** load plugins that aren't installed (e.g. a private
package kept in its own repo, outside this workspace and its lockfile):

    [toolkit]                      # in user/toolkit.toml
    plugin_dirs = ["~/Projects/my-private-plugin"]

or RTK_PLUGIN_DIRS (paths separated by ":"). Each folder needs a pyproject.toml
with the same [project.entry-points."rtk.plugins"] table; its src/ (or the
folder itself) goes on the import path. It may only depend on what's installed here. Each plugin declares the plugin
API it targets (`api = 1`); the registry refuses one this core doesn't support.
"""

import copy
import importlib
import os
import sys
import tomllib
from importlib import metadata
from types import SimpleNamespace
from typing import Any

from . import PLUGIN_API, SUPPORTED_PLUGIN_APIS

GROUP = "rtk.plugins"
KINDS = ("source", "check", "scorer", "output", "format", "renderer", "linter", "rules")


class PluginError(Exception):
    pass


class Plugin:
    """Base for every plugin. Settings come from [plugins.<name>] over `defaults`."""

    kind = ""
    name = ""
    api = PLUGIN_API
    description = ""
    defaults: dict[str, Any] = {}
    # optional: {key: {"type", "label", "help", "min", "max", "choices", "advanced"}}
    # for the preferences page and `toolkit check`; see rtk_core.schema
    settings_schema: dict[str, dict[str, Any]] = {}

    # {key: what the setting does, how a run uses it and what changing it does}, shown in its tooltip
    settings_help: dict[str, str] = {}

    def __init__(self, ctx=None, settings=None):
        self.ctx = ctx
        self.settings = {**copy.deepcopy(self.defaults), **(settings or {})}
        self.setup()

    def setup(self):
        """Validate and pre-compile settings. Raise PluginError on bad settings."""


_registry = None
_extra: dict[tuple[str, str], type] = {}  # plugins registered in-process (tests, one-off scripts)


def _entry_points():
    out = {}
    for ep in metadata.entry_points(group=GROUP):
        kind, _, name = ep.name.partition(".")
        out[(kind, name)] = ep
    return out


LOCAL_ENV = "RTK_PLUGIN_DIRS"


class LocalPlugin:
    """An entry point from a local plugin folder (looks like metadata.EntryPoint)."""

    def __init__(self, value, dist, version, folder):
        self.value, self.folder = value, folder
        self.dist = SimpleNamespace(name=f"{dist} (local: {folder})", version=version)

    def load(self):
        mod, _, attr = self.value.partition(":")
        obj: Any = importlib.import_module(mod)
        for part in attr.split(".") if attr else []:
            obj = getattr(obj, part)
        return obj


def local_dirs(paths=None):
    """Folders from RTK_PLUGIN_DIRS and [toolkit] plugin_dirs in the config of `paths`
    (default: the user's home, RESUME_TOOLKIT_HOME or <repo>/user)."""
    from .paths import Paths

    dirs = [d for d in os.environ.get(LOCAL_ENV, "").split(os.pathsep) if d]
    paths = paths or Paths()
    try:
        if paths.config.exists():
            dirs += tomllib.loads(paths.config.read_text()).get("toolkit", {}).get("plugin_dirs", [])
    except tomllib.TOMLDecodeError:
        pass  # Config.load reports a broken config; discovery shouldn't crash on it
    return [paths.resolve(d) for d in dirs]


def _local_entry_points():
    out = {}
    for folder in local_dirs():
        py = folder / "pyproject.toml"
        if not py.exists():
            raise PluginError(f"plugin folder {folder} has no pyproject.toml ([toolkit] plugin_dirs / {LOCAL_ENV})")
        meta = tomllib.loads(py.read_text()).get("project", {})
        src = folder / "src" if (folder / "src").is_dir() else folder
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        for key, value in meta.get("entry-points", {}).get(GROUP, {}).items():
            kind, _, name = key.partition(".")
            out[(kind, name)] = LocalPlugin(value, meta.get("name", folder.name), meta.get("version", "?"), folder)
    return out


def reset():
    """Forget discovered plugins (after changing RTK_PLUGIN_DIRS or the config in-process)."""
    global _registry
    _registry = None


def register(cls):
    """Register a plugin class without an entry point (tests, local scripts)."""
    _extra[(cls.kind, cls.name)] = cls
    return cls


def unregister(cls):
    _extra.pop((cls.kind, cls.name), None)


def available():
    global _registry
    if _registry is None:
        _registry = {**_entry_points(), **_local_entry_points()}
    return {**_registry, **_extra}


def plugin_class(kind, name):
    found = available().get((kind, name))
    if found is None:
        have = sorted(n for k, n in available() if k == kind)
        raise PluginError(f"no {kind} plugin named {name!r} is installed (installed: {', '.join(have) or 'none'})")
    cls: Any = found if isinstance(found, type) else found.load()
    api = getattr(cls, "api", None)
    if api not in SUPPORTED_PLUGIN_APIS:
        raise PluginError(
            f"{kind} plugin {name!r} targets plugin API {api}; this rtk-core supports "
            f"{sorted(SUPPORTED_PLUGIN_APIS)}. Update the plugin or rtk-core (see VERSIONING.md)."
        )
    if cls.kind != kind or cls.name != name:
        raise PluginError(f"entry point {kind}.{name} loads {cls.__name__}, which says it is {cls.kind}.{cls.name}")
    return cls


def create(kind, name, ctx, settings=None):
    """An instance of plugin <kind>.<name> with its settings from the config
    (or `settings`, if given)."""
    cls = plugin_class(kind, name)
    if settings is None and ctx is not None and ctx.config is not None:
        settings = ctx.config.plugin_settings(name)
    return cls(ctx, settings)


def describe():
    """[(kind, name, distribution, version, api, description)] for every installed plugin."""
    rows = []
    for (kind, name), found in sorted(available().items()):
        dist = version = "-"
        if not isinstance(found, type) and found.dist is not None:
            dist, version = found.dist.name, found.dist.version
        try:
            cls: Any = found if isinstance(found, type) else found.load()
            rows.append((kind, name, dist, version, getattr(cls, "api", "?"), cls.description))
        except Exception as e:  # a broken plugin shouldn't hide the others
            rows.append((kind, name, dist, version, "?", f"(fails to load: {e})"))
    return rows
