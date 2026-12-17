#!/bin/bash
# Run the job watcher (package rtk-jobwatch) with a profile from user/toolkit.toml.
# The results page opens when the run starts and fills in live.
#
#   scripts/jobwatch.sh                    default profile
#   scripts/jobwatch.sh --profile boards   another combination of plugins
#   scripts/jobwatch.sh --dry-run --max-pages 3   test run, saves nothing
#   scripts/jobwatch.sh --help             every option
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v uv >/dev/null; then
  echo "jobwatch needs uv: python3.12 -m pip install uv (then: pyenv rehash)" >&2
  exit 1
fi
export JOBWATCH_PROG=jobwatch.sh   # name shown in help and error messages
exec uv run --quiet jobwatch "$@"
