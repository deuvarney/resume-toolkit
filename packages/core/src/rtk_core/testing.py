"""Helpers for package tests: a sandboxed context with the SAMPLE config.

Tests never read the user's private files. `sample_config()` is the fictional
user's examples/user/toolkit.toml, so every package's tests also prove the sample
config works; `sandbox(tmp_path)` puts the home folder in a temp directory.
"""

import logging
import os

from .api import Context
from .config import Config
from .paths import Paths, repo_root

REPO = repo_root()
SAMPLE_CONFIG = REPO / "examples" / "user" / "toolkit.toml"


def isolate(monkeypatch, home):
    """Point the toolkit at an empty home and no local plugin folders, so a test never
    reads the developer's user/ folder or loads their private plugins (#6). The root
    conftest.py applies it to every package test; baselines and the privacy guard
    (tests/) keep using the real files on purpose."""
    from . import plugins
    from .paths import HOME_ENV

    os.makedirs(home, exist_ok=True)
    monkeypatch.setenv(HOME_ENV, str(home))
    monkeypatch.delenv(plugins.LOCAL_ENV, raising=False)
    plugins.reset()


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


def check_source(source, days=1, max_pages=2, max_details=3):
    """The contract every job source must meet (call it from the source's own tests,
    with the network replaced by canned responses). Returns the jobs it listed.

    - It has a name, a description, `terms` (what the site allows) and the plugin API.
    - `handles` names only real filters, and use_filters() stores them.
    - pages() yields Page objects; every job has the job fields, this source's name,
      and an ID unique across the run that starts with something source-specific.
    - details() returns (lines, dict); lines are strings ("## " headings, "• " bullets).
    """
    from . import SUPPORTED_PLUGIN_APIS
    from .api import JOB_FIELDS, Filters, Page

    assert source.kind == "source" and source.name, "a source needs kind 'source' and a name"
    assert source.description, f"{source.name}: add a one-line description"
    assert source.terms, f"{source.name}: say which terms it follows (Source.terms)"
    assert source.api in SUPPORTED_PLUGIN_APIS, f"{source.name}: targets plugin API {source.api}"
    unknown = set(source.handles) - set(vars(Filters()))
    assert not unknown, f"{source.name}: handles unknown filters {sorted(unknown)}"
    filters = Filters(days=days)
    source.use_filters(filters)
    assert source.filters is filters, f"{source.name}: use_filters() must keep the filters"

    jobs, ids = [], set()
    for page in source.pages(days, max_pages):
        assert isinstance(page, Page), f"{source.name}: pages() must yield Page objects"
        for j in page.jobs:
            missing = [k for k in JOB_FIELDS if k not in j]
            assert not missing, f"{source.name}: job {j.get('id')!r} lacks {missing}"
            assert j["source"] == source.name, f"{source.name}: job {j['id']!r} has source {j['source']!r}"
            assert j["id"] not in ids, f"{source.name}: duplicate job ID {j['id']!r}"
            assert isinstance(j["industries"], list), f"{source.name}: industries must be a list"
            assert str(j["url"]).startswith("https://"), f"{source.name}: job {j['id']!r} needs an https URL"
            ids.add(j["id"])
            jobs.append(j)
    for j in jobs[:max_details]:
        got = source.details(j)
        assert isinstance(got, tuple) and len(got) == 2, f"{source.name}: details() returns (lines, dict)"
        lines, extra = got
        assert isinstance(extra, dict), f"{source.name}: details()' second item is a dict"
        assert all(isinstance(x, str) for x in lines), f"{source.name}: description lines are strings"
    return jobs
