"""Where things live.

Everything about the user is under one private folder, the *home*: `user/` in the
repo by default, or wherever RESUME_TOOLKIT_HOME points (e.g. a synced or
connector-backed folder). Code and samples live in the repo.

    <home>/toolkit.toml       config: run profiles + plugin settings
    <home>/base/              base resume and cover letter
    <home>/reference/         facts, profile, application log, ratings, answers
    <home>/tailored/          tailored documents, one folder per company
    <home>/jobs/              job watcher results, state, logs, saved postings
"""

import os
from pathlib import Path

HOME_ENV = "RESUME_TOOLKIT_HOME"


def repo_root(start=None):
    """The monorepo root: the nearest folder up from `start` (default: the
    current directory, then this file) that holds packages/core."""
    for base in ([Path(start)] if start else []) + [Path.cwd(), Path(__file__).resolve()]:
        for d in [base, *base.parents]:
            if (d / "packages" / "core" / "pyproject.toml").exists():
                return d
    return Path.cwd()


class Paths:
    def __init__(self, home=None, repo=None):
        self.repo = Path(repo) if repo else repo_root()
        self.home = Path(home or os.environ.get(HOME_ENV) or self.repo / "user").expanduser()

    @property
    def config(self):
        return self.home / "toolkit.toml"

    @property
    def jobs(self):
        return self.home / "jobs"

    @property
    def reference(self):
        return self.home / "reference"

    @property
    def base(self):
        return self.home / "base"

    @property
    def tailored(self):
        return self.home / "tailored"

    @property
    def examples(self):
        return self.repo / "examples"

    def resolve(self, p):
        """A path from the config: `~` expands, absolute stays, relative is
        relative to the home folder."""
        p = Path(p).expanduser()
        return p if p.is_absolute() else self.home / p

    def shown(self, p):
        """A path for messages: relative to the repo when it's inside it."""
        p = Path(p)
        for base in (self.repo,):
            try:
                return p.relative_to(base)
            except ValueError:
                pass
        return p
