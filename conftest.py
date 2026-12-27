"""Shared by every test in the repo. Package tests (packages/*/tests) run with an
isolated, empty home and no local plugin folders, so they give the same result on any
machine (#6). Repo-level tests (tests/: baselines, privacy guard, samples) are left
alone: they're meant to read the real files."""

from pathlib import Path

import pytest

from rtk_core import plugins
from rtk_core.testing import isolate


@pytest.fixture(autouse=True)
def _isolated_home(request, tmp_path_factory, monkeypatch):
    if "packages" not in Path(str(request.node.path)).parts:
        yield
        return
    isolate(monkeypatch, tmp_path_factory.mktemp("home"))
    yield
    plugins.reset()
