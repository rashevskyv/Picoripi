"""Problem definitions and defaults of the Splatoon Raiders (Nintendo Switch 2) plugin."""
from plugins.common.config_factory import generate_base_config

PLUGIN_PREFIX = "SPR"
TITLE_ID = "0400380020056000"
SOURCE_SUBFOLDER = "romfs/Mals"
# The game reads the .110 archives (version 1.1.0); the English slot is the project's source (the Original column).
TEXT_ARCHIVE = "USen.Product.110.sarc.zs"
# No Russian slot: the translation goes into both English slots, base (.100) and update (.110) archives.
TARGET_ARCHIVES = tuple(f"{lang}.Product.{ver}.sarc.zs" for lang in ("USen", "EUen") for ver in ("100", "110"))
REFERENCE_LANGUAGES = ("JPja", "EUfr", "EUde")   # Japanese is the original; the reference columns, in this order
FONT_ARCHIVE = "romfs/Font/Font.Nin_Ounce_NVN2.bfarc.zs"
SIZE_TABLES = tuple(f"romfs/System/Resource/ResourceSizeTable.Product.{ver}.Nin_Ounce_NVN2.rsizetable.zs"
                    for ver in ("100", "110"))
MODS_TARGET = "mods"
# What the wizard copies out of the package: the text, the font archive and the resource size tables.
UNPACKED_PREFIXES = ("romfs/Mals/", FONT_ARCHIVE) + SIZE_TABLES

PROBLEM_DEFINITIONS, DEFAULT_DETECTION_SETTINGS, DEFAULT_AUTOFIX_SETTINGS = generate_base_config(
    PLUGIN_PREFIX,
    overrides={
        "autofix_settings": {
            "TAG_WARNING": False,
            "SINGLE_WORD_SUBLINE": False,
            "SINGLE_WORD_SUBLINE_NON_START": False,
            "MISSING_ICON_SPACING": False,
        },
        # No font map: every tag ({pause:15}, {color:0}) would count as an icon; they draw nothing in this game.
        "detection_settings": {"SHORT_LINE": False, "MISSING_ICON_SPACING": False},
    },
)
