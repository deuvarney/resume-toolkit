"""user/toolkit.toml: run profiles and per-plugin settings.

    config_version = 1

    [jobwatch]
    profile = "default"             # used when a run doesn't pass --profile

    [profiles.default]              # one combination of plugins
    sources = ["builtin"]
    checks  = ["title", "us_location", "stack", "eligibility"]
    scorers = ["salary", "skills", ...]
    outputs = ["viewer", "report"]

    [profiles.boards]               # another, starting from default
    extends = "default"
    sources = ["boards"]

    [documents]                     # resume rendering
    resume_format = "classic"
    ...

    [plugins.<name>]                # settings for one plugin, by name

A profile key that's missing falls back to the profile it extends. Plugin names
are unique across kinds, so [plugins.<name>] is never ambiguous.
"""

import tomllib
from typing import Any

from . import CONFIG_VERSION

PIPELINE_KEYS = ("sources", "checks", "scorers", "outputs")


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, data, path=None):
        self.data, self.path = data, path
        version = data.get("config_version")
        if version is None:
            raise ConfigError(f"{path}: missing config_version (this toolkit reads version {CONFIG_VERSION})")
        if version != CONFIG_VERSION:
            raise ConfigError(
                f"{path}: config_version {version}, but this toolkit reads version "
                f"{CONFIG_VERSION}. See VERSIONING.md for what changed and how to update it."
            )

    @classmethod
    def load(cls, path, example=None):
        if not path.exists():
            hint = f"\nStart from the sample: uv run toolkit init   (copies {example})" if example else ""
            raise ConfigError(f"no config at {path}.{hint}")
        try:
            return cls(tomllib.loads(path.read_text()), path)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{path}: {e}") from None

    def section(self, name):
        return self.data.get(name, {})

    def plugin_settings(self, name):
        return dict(self.data.get("plugins", {}).get(name, {}))

    @property
    def profiles(self):
        return self.data.get("profiles", {})

    def default_profile(self):
        return self.section("jobwatch").get("profile", "default")

    def profile(self, name=None):
        """{"sources": [...], "checks": [...], "scorers": [...], "outputs": [...],
        "description": str} with `extends` resolved."""
        name = name or self.default_profile()
        seen: set[str] = set()
        chain: list[str] = []
        while name:
            if name in seen:
                raise ConfigError(f"profile {name!r} extends itself (via {' -> '.join(chain)})")
            if name not in self.profiles:
                raise ConfigError(f"no profile {name!r} in {self.path} (have: {', '.join(self.profiles) or 'none'})")
            seen.add(name)
            chain.append(name)
            name = self.profiles[name].get("extends")
        out: dict[str, Any] = {k: [] for k in PIPELINE_KEYS}
        out["description"] = ""
        for n in reversed(chain):
            out.update({k: v for k, v in self.profiles[n].items() if k != "extends"})
        out["name"] = chain[0]
        return out
