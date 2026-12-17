"""uv run company-signals: check the ratings and layoff files the job watcher reads.

uv run company-signals --check              what loads from each file
uv run company-signals --unrated [DAY]      matched companies due for a rating lookup
uv run company-signals --company "Stripe"   what the watcher would show
"""

import argparse
import datetime as dt
import json
import sys

from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_core.util import help_formatter

from . import core


def settings(paths):
    from . import CompanySignals

    cfg = Config.load(paths.config) if paths.config.exists() else None
    s = {**CompanySignals.defaults, **(cfg.plugin_settings("company_signals") if cfg else {})}
    s["_home"] = str(paths.home)
    return s


def day_companies(paths, day):
    path = paths.jobs / f"{day}.json"
    if not path.exists():
        sys.exit(f"no {paths.shown(path)}")
    state = json.loads(path.read_text())
    return sorted({j.get("company", "") for j in state.get("matches", {}).values() if j.get("company")})


def main(argv=None):
    """Check the ratings and layoff files the job watcher reads, and list companies due for a rating lookup."""
    ap = argparse.ArgumentParser(
        prog="company-signals",
        formatter_class=help_formatter(),
        description="Check the company-signal files the job watcher reads.",
    )
    ap.add_argument("--check", action="store_true", help="show what loads from the ratings file and each layoff CSV")
    ap.add_argument(
        "--unrated",
        nargs="?",
        const=dt.date.today().isoformat(),
        metavar="DAY",
        help="list a day's matched companies due for a rating lookup: never checked, or "
        "checked longer ago than stale_after_days (default: today)",
    )
    ap.add_argument("--company", metavar="NAME", help="show what the watcher would display for one company")
    args = ap.parse_args(argv)
    paths = Paths()
    cfg = settings(paths)
    if not (args.check or args.unrated or args.company):
        args.check = True
    if args.check:
        report: list[str] = []
        ratings, layoffs = core.load_ratings(cfg), core.load_layoffs(cfg, report)
        print(f"ratings: {len(ratings)} rows from {cfg['ratings_file']}")
        print(f"layoffs: {len(layoffs)} rows from {len(core.layoff_files(cfg))} file(s) in {cfg['layoffs_dir']}")
        for line in report:
            print("  " + line)
    if args.unrated or args.company:
        signals = core.load(cfg)
        if args.company:
            print(json.dumps(core.summarize(args.company, signals, cfg), indent=1))
        if args.unrated:
            groups = core.due_for_lookup(day_companies(paths, args.unrated), signals, cfg)
            total = sum(len(v) for v in groups.values())
            print(
                f"{total} matched companies on {args.unrated} are due for a rating lookup "
                f"(ratings and 'not found' checks expire after {cfg['stale_after_days']} days):"
            )
            for label, names in (
                ("never checked", groups["never"]),
                ("rating expired", groups["stale"]),
                ("'not found' check expired", groups["recheck"]),
            ):
                if names:
                    print(f"  {label} ({len(names)}):")
                    for c in names:
                        print("    " + c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
