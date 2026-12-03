"""Label to cue color; the single owner of this table (data-model.md HotCue colors)."""

from reallyhotcues.model import RGB, Label

COLORS: dict[Label, RGB] = {
    Label.INTRO: (0x2E, 0x86, 0xFF),
    Label.VERSE: (0x22, 0xC5, 0x5E),
    Label.PRE_CHORUS: (0xEA, 0xB3, 0x08),
    Label.CHORUS: (0xEF, 0x44, 0x44),
    Label.POST_CHORUS: (0xEC, 0x48, 0x99),
    Label.DROP: (0xF9, 0x73, 0x16),
    Label.BREAKDOWN: (0xA8, 0x55, 0xF7),
    Label.BRIDGE: (0x06, 0xB6, 0xD4),
    Label.OUTRO: (0x64, 0x74, 0x8B),
    Label.FIRST_SOUND: (0xFF, 0xFF, 0xFF),
}


def hex_color(rgb: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)
