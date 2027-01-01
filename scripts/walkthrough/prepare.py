#!/usr/bin/env python3
"""Make a throwaway home folder for the walkthrough: the sample user, the offline source, one day of made-up
results and one already-read application form. `python3 prepare.py <folder>`; the folder must not exist."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

PROFILE = """
[profiles.walkthrough]
extends = "default"
description = "Made-up jobs, no network (the visual walkthrough)"
sources = ["walkthrough"]
"""

FORM = {
    "platform": "greenhouse", "board": "acme", "id": "1234567", "title": "Staff Software Engineer",
    "location": "United States", "url": "https://job-boards.greenhouse.io/acmecorp/jobs/1234567", "lines": [],
    "questions": [
        {"label": "Are you legally authorized to work in the United States?", "type": "select", "required": True,
         "options": ["Yes", "No"], "section": "application"},
        {"label": "What is the last book you enjoyed?", "type": "long text", "required": True, "options": [],
         "section": "application"},
        {"label": "Gender", "type": "select", "required": False, "options": ["Decline to answer"],
         "section": "demographic"},
    ],
}


def main(argv):
    home = Path(argv[0]).resolve()
    shutil.copytree(ROOT / "examples" / "user", home)
    shutil.rmtree(home / "jobs", ignore_errors=True)
    config = home / "toolkit.toml"
    text = config.read_text().replace("plugin_dirs = []", f'plugin_dirs = ["{HERE / "source"}"]', 1)
    text = text.replace('profile = "default"', 'profile = "walkthrough"', 1)
    config.write_text(text + PROFILE)
    env = {**os.environ, "RESUME_TOOLKIT_HOME": str(home)}
    subprocess.run(["uv", "run", "--quiet", "jobwatch", "--no-open"], cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    form = home / "jobs" / "applications" / "acmecorp_1234567"
    form.mkdir(parents=True)
    (form / "form.json").write_text(json.dumps(FORM, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
