# The everyday commands. `make` (or `make help`) lists them.
.DEFAULT_GOAL := help
UV := uv run --quiet
PY_PATHS := packages tests

.PHONY: walkthrough help sync check fix lint format types test test-fast cov audit readmes readmes-check privacy hooks ci serve

help:  ## list the commands
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

walkthrough:  ## visual check: do the testing guide's steps in real Chrome, screenshot each (opt-in)
	node --experimental-websocket scripts/walkthrough/run.mjs $(ARGS)

serve:  ## the pages with your files connected, on this machine (toolkit-server)
	$(UV) toolkit-server

sync:  ## install every package into .venv (after pulling, or editing a pyproject.toml)
	uv sync

check: lint types readmes-check test  ## everything: lint, format check, types, READMEs, all tests (run before a commit)

fix:  ## auto-fix lint findings and format the code
	$(UV) ruff check $(PY_PATHS) --fix
	$(UV) ruff format $(PY_PATHS)

lint:  ## lint and check formatting (no changes)
	$(UV) ruff check $(PY_PATHS)
	$(UV) ruff format --check $(PY_PATHS)

format:  ## format the code
	$(UV) ruff format $(PY_PATHS)

types:  ## type-check every package
	$(UV) mypy

test:  ## all tests, including baselines over your data (user/) and Chrome tests
	$(UV) pytest

test-fast:  ## tests without the baselines and the slow Chrome/subprocess ones
	$(UV) pytest -m "not baseline and not slow" -x

cov:  ## tests with a coverage report (htmlcov/index.html for details)
	$(UV) pytest --cov --cov-report=term --cov-report=html

audit:  ## check locked dependencies against known vulnerabilities (needs network)
	uv export --format requirements-txt --no-hashes --no-emit-workspace --no-emit-project --quiet > .audit-requirements.txt
	uvx --quiet --from pip-audit python -m pip_audit --strict -r .audit-requirements.txt; status=$$?; rm -f .audit-requirements.txt; exit $$status

readmes:  ## regenerate the reference part of every package README
	$(UV) toolkit readmes

readmes-check:
	$(UV) pytest tests/test_readmes.py -q

privacy:  ## fail if anything about you appears in a file git would track
	$(UV) pytest tests/test_privacy.py -q

hooks:  ## turn on the repo's git hooks (.githooks/pre-commit)
	git config core.hooksPath .githooks
	@echo "pre-commit hook on: lint, types, privacy, READMEs, fast tests"

ci:  ## what CI runs (no private data; Chrome for the results-page tests)
	$(UV) ruff check $(PY_PATHS)
	$(UV) ruff format --check $(PY_PATHS)
	$(UV) mypy
	$(UV) pytest -m "not baseline"
