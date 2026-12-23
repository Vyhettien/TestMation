"""Names of the built-in Testywhere themes in older versions, and the names they have today.

Kept apart from `theme` (which loads zipfile, XML and many patterns) so the settings migration
that runs before every command (`core.settings`) stays fast.
"""

from __future__ import annotations

SUBTHEME_SEPARATOR = "/"

# A renamed theme: every `<old>/<sub-theme>` follows it.
RENAMED_THEMES = {"minecraft": "the_world"}
# Whole names: themes that became sub-themes, and renamed sub-themes.
RENAMED_SPECS = {
    "minecraft_end": "the_world/the_end",
    "minecraft_nether": "the_world/the_nether",
    "default/xanh_duong": "default/testmation",
    "default/xanh_la": "default/leaf",
}


def canonical_spec(spec: object) -> object:
    """A theme setting with an old built-in name written the new way (minecraft_end ->
    the_world/the_end, default/xanh_la -> default/leaf); anything else is returned as is."""
    if not isinstance(spec, str):
        return spec
    if spec in RENAMED_SPECS:
        return RENAMED_SPECS[spec]
    name, separator, sub = spec.partition(SUBTHEME_SEPARATOR)
    if name in RENAMED_THEMES:
        return RENAMED_THEMES[name] + separator + sub
    return spec


def old_builtin_names() -> set[str]:
    """Theme names of older versions: kept from user themes, as they mean a built-in theme."""
    return set(RENAMED_THEMES) | {spec for spec in RENAMED_SPECS if SUBTHEME_SEPARATOR not in spec}
