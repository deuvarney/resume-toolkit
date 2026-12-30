"""Chrome gets a second go when it produces nothing (no real Chrome is started)."""

import pytest

import rtk_render_chrome as rc
from rtk_core.plugins import PluginError


def fake(monkeypatch, produces_on):
    runs = []

    def run(binary, args, wait_for, timeout):
        runs.append(1)
        if len(runs) == produces_on:
            wait_for.write_text("pdf")

    monkeypatch.setattr(rc, "run_chrome", run)
    return runs


def test_a_second_go_after_nothing(tmp_path, monkeypatch):
    runs = fake(monkeypatch, 2)
    rc.chrome("chrome", [], tmp_path / "out.pdf")
    assert len(runs) == 2


def test_it_gives_up_after_two(tmp_path, monkeypatch):
    runs = fake(monkeypatch, 99)
    with pytest.raises(PluginError, match="did not produce"):
        rc.chrome("chrome", [], tmp_path / "out.pdf")
    assert len(runs) == 2
