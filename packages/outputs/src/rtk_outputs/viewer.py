"""The results page: <home>/jobs/index.html plus one data file per day.

    [plugins.viewer]
    template = ""          # optional: path to your own page template (default: viewer.html here)

During a run the day's data file is rewritten after every listing page and
job (atomic rename) with a `live` block; the open page re-reads that local file
every few seconds. Only local files change; nothing is requested from any site.
"""

import json
from pathlib import Path

from rtk_core.api import Output
from rtk_core.util import write_atomic

TEMPLATE = Path(__file__).resolve().parent / "viewer.html"


class Viewer(Output):
    name = "viewer"
    description = "Results page with filters, live progress during a run, day picker"
    defaults = {"template": ""}

    def setup(self):
        t = self.settings.get("template")
        self.template = self.ctx.paths.resolve(t) if t and self.ctx else TEMPLATE

    def publish(self, label, day, state, views, live):
        out = self.ctx.paths.jobs
        data_dir = out / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        runs = state["runs"]
        data = {
            "day": day,
            "jobs": views,
            "runs": [
                {k: r.get(k) for k in ("at", "days", "pages", "listed", "seconds", "new", "seen_before", "status")}
                for r in runs
            ],
            "errors": [e for r in runs for e in r["errors"]],
            "live": live,
        }
        write_atomic(
            data_dir / f"{label}.js",
            "window.JOBWATCH = window.JOBWATCH || {};\n"
            f"JOBWATCH[{json.dumps(label)}] = {json.dumps(data, ensure_ascii=False)};\n",
        )
        days = sorted(p.stem for p in data_dir.glob("????-??-??.js"))
        write_atomic(
            data_dir / "index.js", f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.days = {json.dumps(days)};\n"
        )
        viewer = out / "index.html"
        template = self.template.read_text()
        if not viewer.exists() or viewer.read_text() != template:
            write_atomic(viewer, template)
        return f"{viewer.as_uri()}#{label}"
