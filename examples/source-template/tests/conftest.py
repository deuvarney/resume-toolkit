"""Put this plugin's src/ on the import path, the same way plugin_dirs loads it."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
