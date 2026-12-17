"""uv run applications: check (and, with --write, tidy) the application log.

uv run applications                    report what would change; writes nothing
uv run applications --write            apply the safe fixes (a backup is saved first)
uv run applications --write --merge    also merge likely duplicates
"""

import argparse
import csv
import datetime as dt
import shutil
import sys

from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_core.util import help_formatter

from .tidy import tidy


def table_path(paths):
    from .applied import Applied

    cfg = Config.load(paths.config) if paths.config.exists() else None
    s = {**Applied.defaults, **(cfg.plugin_settings("applied") if cfg else {})}
    return paths.resolve(s["table"])


def main(argv=None):
    """Check the application log for duplicates, odd dates and spellings; tidy it with --write."""
    ap = argparse.ArgumentParser(
        prog="applications",
        formatter_class=help_formatter(),
        description="Check reference/applications.csv for duplicate rows, dates in other formats, status "
        "spellings and garbled cells. Nothing is written without --write; a backup is saved first.",
    )
    ap.add_argument("--write", action="store_true", help="apply the safe fixes to the file (after a backup)")
    ap.add_argument("--merge", action="store_true", help="with --write: also merge likely duplicates into one row")
    args = ap.parse_args(argv)
    if args.merge and not args.write:
        ap.error("--merge needs --write")
    paths = Paths()
    path = table_path(paths)
    if not path.exists():
        sys.exit(f"no {paths.shown(path)}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        columns = reader.fieldnames or []
    res = tidy(rows, columns, merge=args.merge)

    print(f"{paths.shown(path)}: {len(rows)} rows")
    sections = [
        ("Fixes" + ("" if args.write else " --write would make"), res.fixes),
        ("Likely duplicates" + ("" if args.merge else " (merge them with --write --merge)"), res.likely),
        ("Look at these yourself", res.warnings),
    ]
    for title, items in sections:
        if items:
            print(f"\n{title} ({len(items)}):")
            for x in items:
                print("  " + x)
    if not any(items for _, items in sections):
        print("Nothing to tidy.")
    if args.write and res.changed:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(f"{path.name}.bak-{stamp}")
        shutil.copy2(path, backup)
        tmp = path.with_name(path.name + ".tmp")
        with tmp.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=res.columns, lineterminator="\n")
            w.writeheader()
            w.writerows(res.rows)
        tmp.replace(path)
        print(f"\nWrote {len(res.rows)} rows. Backup: {paths.shown(backup)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
