"""toolkit-server: the toolkit's pages, served from this machine."""

import argparse
import sys
import webbrowser

from rtk_core.paths import Paths
from rtk_core.util import help_formatter

from .app import Server

DEFAULT_PORT = 8765


def main(argv: list[str] | None = None, paths: Paths | None = None) -> int:
    """Serve the pages with your files connected, and run the toolkit's commands from them (this machine only)."""
    ap = argparse.ArgumentParser(prog="toolkit-server", formatter_class=help_formatter(), description=main.__doc__)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT}; 0 picks a free one")
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    args = ap.parse_args(argv)
    paths = paths or Paths()
    if not paths.home.is_dir():
        sys.exit(f"toolkit-server: no home folder at {paths.shown(paths.home)} (run: uv run toolkit init)")
    try:
        server = Server(paths, args.port)
    except OSError as e:
        sys.exit(f"toolkit-server: can't listen on port {args.port} ({e.strerror}); try --port 0")
    print(f"Serving {paths.shown(paths.home)} at:\n  {server.url}\nCtrl-C to stop.", flush=True)
    if not args.no_open:
        webbrowser.open(server.url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping…", file=sys.stderr)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
