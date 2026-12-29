"""The data the stories draw with, from the same code as the demo: the default plugin's profiles and
layouts, the classic format's pages and the sample user's documents. Writes generated/book.json."""

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

spec = importlib.util.spec_from_file_location("build_demo", ROOT / "scripts" / "build_demo.py")
assert spec and spec.loader
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def main() -> None:
    base = ROOT / "examples" / "user" / "base"
    out = HERE / "generated"
    out.mkdir(exist_ok=True)
    data = {
        "book": build.demo_rules(),
        "resume": (base / "Resume_Base.txt").read_text(),
        "letter": (base / "CoverLetter_Base.txt").read_text(),
    }
    (out / "book.json").write_text(json.dumps(data, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
