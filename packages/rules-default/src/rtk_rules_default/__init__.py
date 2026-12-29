"""The shipped resume and cover letter profiles (profiles.toml)."""

import tomllib
from pathlib import Path
from typing import Any

from rtk_core.api import RuleSet

FILE = Path(__file__).with_name("profiles.toml")
LAYOUTS = Path(__file__).with_name("layouts.toml")


class DefaultRules(RuleSet):
    name = "default"
    description = "Resume and cover letter profiles to start from"

    def profiles(self) -> list[dict[str, Any]]:
        return tomllib.loads(FILE.read_text())["profile"]

    def layouts(self) -> list[dict[str, Any]]:
        return tomllib.loads(LAYOUTS.read_text())["layout"]
