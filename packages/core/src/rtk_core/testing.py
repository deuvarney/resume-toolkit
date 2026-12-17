"""Helpers for package tests: a sandboxed context with the SAMPLE config.

Tests never read the user's private files. `sample_config()` is the fictional
user's examples/user/toolkit.toml, so every package's tests also prove the sample
config works; `sandbox(tmp_path)` puts the home folder in a temp directory.
"""

import logging

from .api import Context
from .config import Config
from .paths import Paths, repo_root

REPO = repo_root()
SAMPLE_CONFIG = REPO / "examples" / "user" / "toolkit.toml"


def sample_config():
    return Config.load(SAMPLE_CONFIG)


def sandbox(tmp_path, config=None, **kw):
    """A Context whose home folder is tmp_path/home (empty), with the sample
    config unless `config` is given."""
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return Context(Paths(home=home, repo=REPO), config or sample_config(), log=logging.getLogger("rtk.test"), **kw)


def settings(name):
    """The sample config's [plugins.<name>]."""
    return sample_config().plugin_settings(name)
