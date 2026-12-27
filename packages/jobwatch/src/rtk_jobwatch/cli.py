"""jobwatch: find jobs worth tailoring a resume for, with the plugins a profile picks."""

import argparse
import os
import sys

from rtk_core.api import Context
from rtk_core.config import Config, ConfigError
from rtk_core.paths import Paths
from rtk_core.plugins import PluginError
from rtk_core.util import help_formatter

from .engine import Pipeline, rebuild, run

EPILOG = """examples:
  jobwatch.sh                         run the default profile, open today's page
  jobwatch.sh --days 3                wider posting window
  jobwatch.sh --profile boards        another combination of plugins
  jobwatch.sh --sources boards,himalayas  override the profile's sources
  jobwatch.sh --dry-run --max-pages 3 quick test, read <home>/jobs/dry-run.md
  jobwatch.sh --sources remotive --max-jobs 5 --dry-run   try one source on five jobs
  jobwatch.sh --profiles              list the profiles in user/toolkit.toml

Safe to run several times a day; later runs add to the same day's page.
Ctrl-C keeps what was checked so far; the next run checks the rest.
Logs: <home>/jobs/logs/jobwatch.log (all) and errors.log (problems)."""


def parse(argv):
    ap = argparse.ArgumentParser(
        prog=os.environ.get("JOBWATCH_PROG", "jobwatch"),
        formatter_class=help_formatter(),
        description="Find jobs worth tailoring a resume for. Which sources, checks, scorers "
        "and outputs run is set by a profile in user/toolkit.toml.",
        epilog=EPILOG,
    )
    # Defaults are None so the startup line can tell "you set this" from "default".
    ap.add_argument("--profile", metavar="NAME", help="profile to run (default: [jobwatch] profile in the config)")
    ap.add_argument("--sources", metavar="A,B", help="override the profile's sources, comma-separated")
    ap.add_argument("--max-pages", type=int, metavar="N", help="stop each source after N listing pages")
    ap.add_argument("--days", type=int, choices=(1, 3, 7), help="posting window in days: 1, 3 or 7")
    ap.add_argument(
        "--max-jobs", type=int, metavar="N", help="open at most N new jobs per source (the rest wait for a later run)"
    )
    ap.add_argument("--dry-run", action="store_true", help="ignore saved state, save nothing, write jobs/dry-run.md")
    ap.add_argument(
        "--no-open", action="store_true", help="don't open the results page (it opens at the start and fills in live)"
    )
    ap.add_argument(
        "--rebuild",
        nargs="?",
        const="today",
        metavar="DAY",
        help="redraw a day's page (default: today) from its saved results; no requests to any site",
    )
    ap.add_argument("--profiles", action="store_true", help="list the config's profiles and exit")
    return ap.parse_args(argv)


def main(argv=None, paths=None, pipeline=None):
    """Run the job watcher with a profile from user/toolkit.toml (see --help)."""
    args = parse(sys.argv[1:] if argv is None else argv)
    paths = paths or Paths()
    try:
        cfg = Config.load(paths.config, paths.shown(paths.examples / "user" / "toolkit.toml"))
        if args.profiles:
            for name in cfg.profiles:
                p = cfg.profile(name)
                mark = " (default)" if name == cfg.default_profile() else ""
                print(f"{name}{mark}: {p.get('description', '')}\n  sources: {', '.join(p['sources'])}")
            return 0
        profile = cfg.profile(args.profile)
        if args.sources:
            profile["sources"] = [s.strip() for s in args.sources.split(",") if s.strip()]
        ctx = Context(paths, cfg.for_profile(profile), dry_run=args.dry_run)  # with the profile's plugin settings
        pipe = pipeline or Pipeline.from_profile(ctx, profile)
    except (ConfigError, PluginError) as e:
        sys.exit(f"jobwatch: {e}")

    if args.rebuild:
        day = ctx.today.isoformat() if args.rebuild == "today" else args.rebuild
        rebuild(ctx, pipe, day, args.no_open)
        return 0

    sources = list(pipe.sources.values())
    if not sources:
        sys.exit(f"jobwatch: profile {pipe.profile_name!r} has no sources")
    src = lambda value: "set" if value is not None else "default"  # noqa: E731
    days_src, pages_src = src(args.days), src(args.max_pages)
    days = args.days if args.days is not None else sources[0].default_days
    configured = {**cfg.section("jobwatch").get("filters", {}), **profile.get("filters", {})}
    if args.days is None and "days" in configured:
        days, days_src = configured["days"], "filters"
    try:
        pipe.set_filters(lambda s: cfg.filters(profile, s.settings), days=days, max_jobs=args.max_jobs)
    except ValueError as e:
        sys.exit(f"jobwatch: {e}")
    cap = max(s.max_pages for s in sources)
    pages_asked = args.max_pages if args.max_pages is not None else cap
    max_pages = max(1, min(pages_asked, cap))  # never above a source's own cap
    pages_note = f", capped from {pages_asked}" if max_pages != pages_asked else ""
    print(
        f"jobwatch: profile {pipe.profile_name} | last {days} day{'s' * (days > 1)} ({days_src})"
        f" | up to {max_pages} listing pages ({pages_src}{pages_note})"
        f" | dry run: {'yes' if args.dry_run else 'no'}"
        f" | open page: {'no' if args.no_open else 'yes'}",
        file=sys.stderr,
    )
    print(f"  {pipe.describe()}", file=sys.stderr)
    for s in sources:
        f = s.filters
        shown = [f"workplace {f.workplace}"] + ([f"max {f.max_jobs} jobs"] if f.max_jobs else [])
        print(
            f"  {s.name}: {s.summary(days) if hasattr(s, 'summary') else s.description} ({', '.join(shown)})",
            file=sys.stderr,
        )
    forget = cfg.section("jobwatch").get("forget_after_days", 120)
    run(ctx, pipe, days, max_pages, args.no_open, forget)
    return 0


if __name__ == "__main__":
    sys.exit(main())
