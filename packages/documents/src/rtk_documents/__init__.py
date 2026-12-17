"""Document engine: parse a resume or cover letter (.txt, CLAUDE.md format),
build its page with a format plugin, write it with renderer plugins, and check
it with linter plugins. `uv run resume-render`, `uv run resume-lint`."""

from .parse import is_cover_letter, is_date, parse_letter, parse_resume  # noqa: F401
