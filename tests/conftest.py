"""Repo-level tests: baselines over your real data, the privacy guard, and the
samples. Each package's own tests live in packages/<name>/tests/.

    uv run pytest                      # everything
    uv run pytest -m "not baseline"    # without your private data (what a fresh clone runs)
    uv run pytest --update-baselines   # accept current outputs as the new baseline
"""

import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--update-baselines", action="store_true", help="write current outputs to tests/baselines/ instead of comparing"
    )


@pytest.fixture
def update_baselines(request):
    return request.config.getoption("--update-baselines")
