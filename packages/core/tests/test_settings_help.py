"""Every setting of every shipped plugin explains itself (#113)."""

from rtk_core import plugins
from rtk_core.schema import settings_schema


def test_every_shipped_setting_has_a_useful_explanation():
    bare = []
    for (kind, name), entry in plugins.available().items():
        if isinstance(entry, type) or entry.dist is None or not entry.value.startswith("rtk_"):
            continue
        if entry.dist.name.startswith("rtk-") and "source_builtin" not in entry.value:
            for key, spec in settings_schema(entry.load()).items():
                if len(spec.get("help", "")) < 25:
                    bare.append(f"{kind}.{name}.{key}")
    assert not bare, sorted(bare)
