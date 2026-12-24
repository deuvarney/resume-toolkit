"""Keep package tests independent of the developer's private plugins."""

import pytest

from rtk_core import plugins
from rtk_core.paths import HOME_ENV


@pytest.fixture(autouse=True)
def isolate_plugin_discovery(tmp_path, monkeypatch):
    monkeypatch.setenv(HOME_ENV, str(tmp_path))
    monkeypatch.delenv(plugins.LOCAL_ENV, raising=False)
    plugins.reset()
    yield
    plugins.reset()
