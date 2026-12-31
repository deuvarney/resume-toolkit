"""uv run eligibility [--only excluded,limited] <posting.md> ...: report the
location verdict for saved postings, using your profile from user/toolkit.toml."""

import sys
from pathlib import Path

from rtk_core.config import Config
from rtk_core.paths import Paths

from .rules import check, load_profile, posting_file


def main(argv=None):
    """Report the location verdict for saved postings, using your applicant profile."""
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    only = None
    if argv[:1] == ["--only"]:
        only, argv = set(argv[1].split(",")), argv[2:]
    paths = Paths()
    cfg = Config.load(paths.config) if paths.config.exists() else None
    settings = cfg.plugin_settings("eligibility") if cfg else {}
    profile = load_profile(paths.resolve(settings.get("profile", "reference/applicant-profile.toml")))
    counts: dict[str, int] = {}
    for path in argv:
        lines, workplace, title, location = posting_file(path)
        r = check(lines, profile, workplace, location, title)
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        if only and r["verdict"] not in only:
            continue
        if not only and r["verdict"] == "none":
            continue
        print(f"[{r['verdict']}] {title}  ({Path(path).name})\n    {r['reason']}")
        for e in r["evidence"]:
            print("    > " + (e[:300] + "…" if len(e) > 300 else e))
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
