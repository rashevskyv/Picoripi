"""Twilight Princess plugin: BMG files, tags, windows, speakers, scenes."""
from utils.atomic_io import atomic_write_text
from utils.constants import user_plugin_dir, user_plugin_file_or_shipped
import os
import time
import re
import json
from typing import Any, Tuple, Dict, List, Set, Optional

from core.i18n import tr
from core.project_library import images
from plugins.base_game_rules import BaseGameRules
from plugins.common.disc_source import write_source_mark
from utils.logging_utils import log_info, log_warning, log_debug, log_error
from utils.utils import convert_spaces_to_dots_for_display

# Load mapping for Ukrainian letters
plugin_dir = os.path.dirname(os.path.abspath(__file__))

# Project source folders, first existing wins: a GameCube or Wii disc, then the Wii U HD title (hd_pack.py).
SOURCE_SUBFOLDERS = ("files/res/Msgus", "content/res/Msguk", "content/res/Msgus")
HD_PRODUCT_CODE = re.compile(rb"<product_code[^>]*>WUP-[A-Z]-AZA[A-Z]<")   # Twilight Princess HD, any region


def _is_hd_title_folder(path: str) -> bool:
    """True for an unpacked Twilight Princess HD title folder: meta/meta.xml names the game, content/res holds text."""
    try:
        with open(os.path.join(path, "meta", "meta.xml"), "rb") as handle:
            meta = handle.read(64 * 1024)
    except OSError:
        return False
    return bool(HD_PRODUCT_CODE.search(meta)) and any(
        os.path.isdir(os.path.join(path, *folder.split("/"))) for folder in SOURCE_SUBFOLDERS[1:])

from .config import (
    PROBLEM_DEFINITIONS,
    PROBLEM_TAG_WARNING,
    PROBLEM_WIDTH_EXCEEDED,
    PROBLEM_SHORT_LINE,
    PROBLEM_EMPTY_ODD_SUBLINE_DISPLAY,
    PROBLEM_SINGLE_WORD_SUBLINE,
    PROBLEM_SINGLE_WORD_SUBLINE_NON_START,
    PROBLEM_EMPTY_FIRST_LINE_OF_PAGE,
    PROBLEM_BAD_SPACING,
    PROBLEM_MISSING_ICON_SPACING,
    PROBLEM_STAR_TAG_RULES
)
from .tag_manager import TagManager
from .problem_analyzer import ProblemAnalyzer
from .text_fixer import TextFixer
from .tag_logic import process_segment_tags_aggressively_zbmg
from .tag_catalog import (
    ESCAPE_ICON_SPECS,
    ICON_TAG_WIDTH as CATALOG_ICON_TAG_WIDTH,
    TP_CATALOG,
)

# In-game text color table from the Twilight Princess message renderer
# (dusklight src/d/d_msg_class.cpp, getFontCCColorTable). Index is the byte
# argument of the {escape:255:0000XX} color tag; None = default (white).
TP_COLOR_TABLE = {
    0: None,        # white (default)
    1: "#f07878",   # red
    2: "#aadc8c",   # green
    3: "#a0b4dc",   # blue
    4: "#dcdc82",   # yellow
    5: "#b4c8e6",   # light blue
    6: "#c8a0dc",   # purple
    7: None,        # white
    8: "#dcaa78",   # orange
}

# Friendly color names for alias/legacy tags -> color index in TP_COLOR_TABLE
TP_COLOR_NAMES = {
    "white": 0,
    "default": 0,
    "red": 1,
    "green": 2,
    "blue": 3,
    "yellow": 4,
    "light_blue": 5,
    "purple": 6,
    "white2": 7,
    "orange": 8,
    # legacy names from earlier plugin versions
    "grey": 5,
    "gray": 5,
}

# {COLOR_RED}/{color:red} style tags (alias/legacy forms)
_COLOR_TAG_RE = re.compile(r'\{(?:COLOR_|color:)([A-Za-z_0-9]+)\}')
# Raw BMG escape form of a color switch: group 255, data = 2-byte code + index byte
_ESCAPE_COLOR_RE = re.compile(r'\{escape:255:0000([0-9a-fA-F]{2})\}')
# Raw BMG escape form of the text scale tag (MSGTAG_SCALE): group 255, code 1,
# argument = u16 scale in percent (e.g. 0096 = 150%)
_ESCAPE_SCALE_RE = re.compile(r'\{escape:255:0001([0-9a-fA-F]{4})\}')
# Friendly editor form of the scale tag: {scale:150} (percent)
_SCALE_TAG_RE = re.compile(r'\{scale:(\d{1,4})\}')
# Any escape tag: group + at least the 2-byte tag code
_ESCAPE_ANY_RE = re.compile(r'\{escape:(\d+):([0-9a-fA-F]{4,})\}')

# All in-game icons are drawn by do_outfont at 24x24 px (times the active text
# scale) and advance the cursor by 24*scale + charSpace (d_msg_class.cpp).
ICON_TAG_WIDTH = 24

# (group, tag_code) -> preview drawing spec for every do_outfont icon tag.
# Colors come from COutFont_c::createPane (d_msg_out_font.cpp).
_ICON_SPECS: Dict[Tuple[int, int], Dict[str, Any]] = {
    # Group 0: GameCube buttons and icons
    (0, 0x0A): {"kind": "circle", "label": "A", "color": "#62a32e"},
    (0, 0x0B): {"kind": "circle", "label": "B", "color": "#c82727"},
    (0, 0x0C): {"kind": "circle", "label": "C", "color": "#c8a032"},
    (0, 0x0D): {"kind": "rect", "label": "L", "color": "#8c8c8c"},
    (0, 0x0E): {"kind": "rect", "label": "R", "color": "#8c8c8c"},
    (0, 0x0F): {"kind": "circle", "label": "X", "color": "#8c8c8c"},
    (0, 0x10): {"kind": "circle", "label": "Y", "color": "#8c8c8c"},
    (0, 0x11): {"kind": "circle", "label": "Z", "color": "#5046a5"},
    (0, 0x12): {"kind": "char", "label": "✚", "color": "#c8c8c8"},
    (0, 0x13): {"kind": "char", "label": "◉", "color": "#c8c8c8"},
    (0, 0x14): {"kind": "char", "label": "◄", "color": "#c8c8c8"},
    (0, 0x15): {"kind": "char", "label": "►", "color": "#c8c8c8"},
    (0, 0x16): {"kind": "char", "label": "▲", "color": "#c8c8c8"},
    (0, 0x17): {"kind": "char", "label": "▼", "color": "#c8c8c8"},
    (0, 0x18): {"kind": "char", "label": "↑", "color": "#c8c8c8"},
    (0, 0x19): {"kind": "char", "label": "↓", "color": "#c8c8c8"},
    (0, 0x1A): {"kind": "char", "label": "←", "color": "#c8c8c8"},
    (0, 0x1B): {"kind": "char", "label": "→", "color": "#c8c8c8"},
    (0, 0x1C): {"kind": "char", "label": "↕", "color": "#c8c8c8"},
    (0, 0x1D): {"kind": "char", "label": "↔", "color": "#c8c8c8"},
    (0, 0x23): {"kind": "char", "label": "◎", "color": "#dc3232"},
    (0, 0x24): {"kind": "char", "label": "◎", "color": "#ffc832"},
    (0, 0x27): {"kind": "circle", "label": "A", "color": "#62a32e"},
    (0, 0x2A): {"kind": "char", "label": "◎", "color": "#ffffff"},
    (0, 0x2C): {"kind": "char", "label": "◆", "color": "#00ffb4"},
    (0, 0x2E): {"kind": "circle", "label": "X", "color": "#8c8c8c"},
    (0, 0x2F): {"kind": "circle", "label": "Y", "color": "#8c8c8c"},
    (0, 0x30): {"kind": "circle", "label": "●", "color": "#464646"},
    (0, 0x39): {"kind": "char", "label": "♥", "color": "#ff3232"},
    (0, 0x3A): {"kind": "char", "label": "♪", "color": "#ffc832"},
    # Group 3: Wii buttons
    (3, 0x01): {"kind": "circle", "label": "A", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x02): {"kind": "circle", "label": "B", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x03): {"kind": "rect", "label": "⌂", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x04): {"kind": "circle", "label": "−", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x05): {"kind": "circle", "label": "+", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x06): {"kind": "circle", "label": "1", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x07): {"kind": "circle", "label": "2", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x08): {"kind": "char", "label": "✚", "color": "#c8c8c8"},
    (3, 0x09): {"kind": "char", "label": "↑", "color": "#c8c8c8"},
    (3, 0x0A): {"kind": "char", "label": "↓", "color": "#c8c8c8"},
    (3, 0x0B): {"kind": "char", "label": "↔", "color": "#c8c8c8"},
    (3, 0x0C): {"kind": "char", "label": "→", "color": "#c8c8c8"},
    (3, 0x0D): {"kind": "char", "label": "←", "color": "#c8c8c8"},
    (3, 0x0E): {"kind": "rect", "label": "▭", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x0F): {"kind": "char", "label": "◎", "color": "#78d2ff"},
    (3, 0x10): {"kind": "rect", "label": "N", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x11): {"kind": "rect", "label": "▭", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x12): {"kind": "char", "label": "✦", "color": "#ffffff"},
    (3, 0x13): {"kind": "circle", "label": "C", "color": "#e8e8e8", "fg": "#222222"},
    (3, 0x14): {"kind": "circle", "label": "Z", "color": "#e8e8e8", "fg": "#222222"},
    # Group 6: bullet marker and its indent
    (6, 0x0A): {"kind": "char", "label": "▪", "color": "#ffffff"},
    (6, 0x0B): {"kind": "blank", "label": "", "color": "#000000"},
}

# TAGS.md is the authoritative source.  Keep all preview semantics in the
# catalogue so parsing, descriptions, and icon rendering cannot drift apart.
ICON_TAG_WIDTH = CATALOG_ICON_TAG_WIDTH
_ICON_SPECS = ESCAPE_ICON_SPECS


class ProblemIDs:
    """Problem i ds implementation."""
    PROBLEM_TAG_WARNING = PROBLEM_TAG_WARNING
    PROBLEM_WIDTH_EXCEEDED = PROBLEM_WIDTH_EXCEEDED
    PROBLEM_SHORT_LINE = PROBLEM_SHORT_LINE
    PROBLEM_EMPTY_ODD_SUBLINE_DISPLAY = PROBLEM_EMPTY_ODD_SUBLINE_DISPLAY
    PROBLEM_SINGLE_WORD_SUBLINE = PROBLEM_SINGLE_WORD_SUBLINE
    PROBLEM_SINGLE_WORD_SUBLINE_NON_START = PROBLEM_SINGLE_WORD_SUBLINE_NON_START
    PROBLEM_EMPTY_FIRST_LINE_OF_PAGE = PROBLEM_EMPTY_FIRST_LINE_OF_PAGE
    PROBLEM_BAD_SPACING = PROBLEM_BAD_SPACING
    PROBLEM_MISSING_ICON_SPACING = PROBLEM_MISSING_ICON_SPACING
    PROBLEM_STAR_TAG_RULES = PROBLEM_STAR_TAG_RULES

class _ParseWindow:
    """The main window as a reference parse on a worker thread sees it: a copy of the editor's tag mapping, nothing else.

    The window's widgets are never read from another thread; the parse only reads and registers tag aliases.
    """

    def __init__(self, window: Any):
        self.default_tag_mappings = dict(getattr(window, "default_tag_mappings", None) or {})


class GameRules(BaseGameRules):
    """Game rules and translation logic for Game."""

    problem_prefix = "ZBMG"
    problem_definitions = PROBLEM_DEFINITIONS
    problem_ids = ProblemIDs
    tag_manager_class = TagManager
    problem_analyzer_class = ProblemAnalyzer
    text_fixer_class = TextFixer
    tag_style = "curly"
    star_section_mode = True
    analyze_whole_string_first = True
    short_problem_names = {"EMPTY_ODD_SUBLINE_DISPLAY": "EmptyOddD", "STAR_TAG_RULES": "StarTag"}
    # Game data this class reads; another BMG game (zelda_tww) overrides these.
    escape_catalog = TP_CATALOG
    color_table = TP_COLOR_TABLE
    color_names = TP_COLOR_NAMES
    data_dir = plugin_dir

    def __init__(self, main_window_ref=None):
        """Initialize a new instance."""
        super().__init__(main_window_ref)
        self.last_loaded_bmg = None
        # Per-window limits edited in Settings: the user's copy (None: in the user's plugin folder, rule 8).
        self.window_layouts_path: Optional[str] = None
        self.translation_map = {}
        self.reverse_translation_map = {}
        self._last_map_path = None
        self._last_map_mtime = 0
        self._map_checked_at = 0.0
        self._map_checked_for = None
        self._aliased_raw_tags: set = set()
        self._aliased_raw_tags_signature = None
        self.load_translation_map()

    def family_plan(self, sources: list, project_dir: Optional[str] = None) -> Any:
        """Twilight Princess family: GameCube, Wii and the two Wii U HD language slots (see family.py)."""
        from pathlib import Path
        from .family import make_rules, plan_for_sources
        rules = make_rules(Path(project_dir) if project_dir else None)  # a fresh rules object: no shared load state
        plan, _units = plan_for_sources(sources, rules)
        return plan

    # Project Manager: the GameCube or Wii disc (USA) is unpacked whole; the project's source is its res/Msgus folder.
    # Wii U HD is added as the user's unpacked title folder (code, content, meta); its source is content/res/Msguk.
    def get_platforms(self) -> list:
        return [{"id": "gc", "label": tr("GameCube")}, {"id": "wii", "label": tr("Wii")},
                {"id": "wiiu", "label": tr("Wii U")}]

    def identify_source(self, path: str) -> Optional[Dict[str, str]]:
        if os.path.isdir(path):
            return {"role": "base", "platform": "wiiu"} if _is_hd_title_folder(path) else None
        return images.base_identity(path, self._declared_ids("disc"))

    def unpack_key_consoles(self) -> List[str]:
        return ["wii"]   # the Wii disc's partition is encrypted

    def unpack_sources(self, sources: Dict[str, str], target_dir: str, progress, is_cancelled) -> Optional[str]:
        base = sources.get("base")
        if not base:
            return None
        done = images.extract(base, target_dir, progress, is_cancelled)
        if done is not None:
            write_source_mark(target_dir, base)   # the build copies this disc (plugins/common/disc_source.py)
        return done

    def get_source_subfolder(self) -> List[str]:
        return list(SOURCE_SUBFOLDERS)

    def get_build_targets(self) -> List[Dict[str, Any]]:
        return [
            {"id": "gc_iso", "label": tr("GameCube disc image (ISO)"), "platforms": ["gc"], "kind": "patch"},
            {"id": "dusk_mod", "label": tr("Dusklight mod (.dusk, needs the original disc)"), "platforms": ["gc"],
             "kind": "patch"},
            {"id": "wiiu_mod", "label": tr("Wii U graphic pack and SDCafiine folder (HD)"), "platforms": ["wiiu"],
             "kind": "layeredfs"},
        ]

    def build_target(self, target_id: str, source_dir: str, translation_dir: str, output_dir: str,
                     progress, is_cancelled) -> str:
        from . import build, hd_pack
        builders = {"gc_iso": build.build_gc_iso, "dusk_mod": build.build_dusk_mod, "wiiu_mod": hd_pack.build_wiiu_mod}
        if target_id not in builders:
            return super().build_target(target_id, source_dir, translation_dir, output_dir, progress, is_cancelled)
        return builders[target_id](source_dir, translation_dir, output_dir, progress, is_cancelled)

    def get_file_formats(self) -> list:
        """Message files (.bmg) and bitmap fonts (.bfn) are binary."""
        from core.formats import DEFAULT_FORMATS, FileFormat
        return [FileFormat((".bmg",), "bytes", "BMG"), FileFormat((".bfn",), "bytes", "BFN"), *DEFAULT_FORMATS]

    def prepare_save_context(self, context) -> None:
        """A BMG is saved by patching the existing file: load the newest version that parses."""
        from .bmg_tool import BMGFile
        for raw in context.existing_versions():
            try:
                bmg = BMGFile()
                bmg.load(raw)
            except Exception as error:
                log_warning(f"Cannot pre-load BMG for {context.relative_path}: {error}. Trying the next version.")
                continue
            self.last_loaded_bmg = bmg
            return

    # -- re-wrap of finished translations (core/reflow.py) ----------------------
    # Window kinds the game fills with running text (signs, credits, location and boss names show lines as typed).
    reflow_kinds = frozenset({0, 1, 5, 8, 9, 11, 13, 14, 15, 16})

    def get_reflow_rules(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        attrs = self.get_message_attributes(block_idx, string_idx)
        if not attrs or attrs.get("fuki_kind") not in self.reflow_kinds:
            return None
        return {"skip_page": self._reflow_skip_page, "grow": True, "hard_break": r"\{escape:0:0007[0-9a-fA-F]{4}\}",
                "glue_left": r"\{escape:255:000000\}", "keep_first_line": attrs["fuki_kind"] == 9,  # "You got X!"
                "measure_as": self._widest_names}

    def _named_escape(self, group: str, data: str) -> bool:
        spec = self.escape_catalog.get_spec(int(group), data)
        return spec is not None and spec.name in ("PLAYER_NAME", "HORSE_NAME", "PLAYER_GENITIV", "HORSE_GENITIV")

    def _widest_names(self, line: str) -> str:
        """The line with every name the game inserts at eight letters, the most the player can type."""
        line = re.sub(r"\{F:(?:Link|Epona)\}|\{PLAYER\}", "Лінкольн", line)
        return re.sub(r"\{escape:(\d+):([0-9a-fA-F]+)\}",
                      lambda m: "Лінкольн" if self._named_escape(*m.groups()) else m.group(0), line)

    def _reflow_skip_page(self, page: str) -> Optional[str]:
        if re.search(r"\{escape:0:(?:0008|0009|001e|001f|0033|0034)", page, re.I):
            return "answer choices"
        if re.search(r"\{escape:6:000[ab]|\{\*\}|\{tab\}", page, re.I):
            return "a list with icons"
        scales = [int(value, 16) for value in re.findall(r"\{escape:255:0001([0-9a-fA-F]{4})", page)]
        scales += [int(value) for value in re.findall(r"\{scale:(\d+)\}", page)]
        if any(value > 100 for value in scales) or "{escape:0:003d" in page:
            return "enlarged text"
        for group, data in re.findall(r"\{escape:(\d+):([0-9a-fA-F]+)\}", page):
            spec = self.escape_catalog.get_spec(int(group), data)
            if spec is not None and spec.render == "dynamic" and not self._named_escape(group, data):
                return "a value the game fills in"
        return None

    def get_dynamic_name_tags(self) -> dict:
        """Twilight Princess BMG dynamic name escape tags.

        In TP BMG files, the player name (Link) and the horse name (Epona)
        are stored as escape tags that the game replaces at runtime.
        These substitutions allow distilled script-matching to find strings
        that contain these tags by treating them as plain text.

        Tag format in editor: {escape:<type>:<hex_data>}
          - Link  -> {escape:0:0000}
          - Epona -> {escape:0:0022}
        """
        return {
            "{PLAYER}": "Link",
            "{escape:0:0000}": "Link",
            "{escape:0:0022}": "Epona",
        }

    def replace_runtime_names_for_ai(self, text: str) -> str:
        """Expose TP's two project-specific runtime names to the language model.

        This is deliberately independent of editor aliases: even if aliases
        have not been loaded yet, AI input contains Link/Epona rather than the
        opaque BMG escapes.  Other control tags remain untouched and can be
        preserved in the translated message.
        """
        result = str(text or "")
        replacements = {
            "{PLAYER}": "Link",
            "{F:Link}": "Link",
            "{f:Link}": "Link",
            "{escape:0:0000}": "Link",
            "{F:Epona}": "Epona",
            "{f:Epona}": "Epona",
            "{escape:0:0022}": "Epona",
            "{escape:6:0000}": "Link's",
            "{escape:6:0001}": "Epona's",
        }
        for tag, visible_name in replacements.items():
            result = result.replace(tag, visible_name)
        return result

    def get_escape_tag_description(self, tag: str) -> str:
        """Return a human-readable explanation for a raw BMG escape tag."""
        match = _ESCAPE_ANY_RE.fullmatch(str(tag))
        if not match:
            return ""
        return self.escape_catalog.describe(int(match.group(1)), match.group(2))

    def get_tag_tooltip(self, tag: str) -> str:
        """Explain a raw or aliased TP tag shown under the mouse cursor."""
        raw = self.replace_aliases_with_tags(str(tag))
        return self.get_escape_tag_description(raw)

    def _ensure_escape_aliases(self, text: str) -> None:
        """Register catalogue names as real, editable aliases for raw tags."""
        if not self.mw:
            return
        mappings = getattr(self.mw, "default_tag_mappings", None)
        if mappings is None:
            mappings = {}
            self.mw.default_tag_mappings = mappings
        # The raw tags that already have an alias; rebuilt when the mapping is replaced or changes size.
        signature = (id(mappings), len(mappings))
        if signature != self._aliased_raw_tags_signature:
            self._aliased_raw_tags = set(mappings.values())
        known = self._aliased_raw_tags
        for match in _ESCAPE_ANY_RE.finditer(str(text)):
            raw_tag = match.group(0)
            # Existing project/user aliases win.  This is important because
            # Edit Alias persists through project settings.
            if raw_tag in known:
                continue
            alias = self.escape_catalog.editor_alias(raw_tag)
            if alias in mappings and mappings[alias] != raw_tag:
                group, data = match.group(1), match.group(2).lower()
                alias = f"{alias[:-1]}:{group}-{data}}}"
            mappings[alias] = raw_tag
            known.add(raw_tag)
        self._aliased_raw_tags_signature = (id(mappings), len(mappings))

    def replace_tags_with_aliases(self, text: str) -> str:
        """Register missing semantic aliases, then use the standard alias engine."""
        self._ensure_escape_aliases(str(text))
        return super().replace_tags_with_aliases(str(text))

    def get_escape_tag_catalog(self) -> Dict[Tuple[int, int], Any]:
        """Expose a copy of the documented Zelda BMG tag catalogue to UI tools."""
        return dict(self.escape_catalog.tags)



    def load_translation_map(self):
        """Load translation map."""
        project_dir = None
        if self.mw and hasattr(self.mw, 'project_manager') and self.mw.project_manager:
            project_dir = self.mw.project_manager.project_dir

        # Every decoded string comes through here: look at the disk at most once a second.
        now = time.monotonic()
        if project_dir == self._map_checked_for and self._last_map_path and now - self._map_checked_at < 1.0:
            return
        self._map_checked_for, self._map_checked_at = project_dir, now

        path = None
        if project_dir:
            proj_path = os.path.join(project_dir, 'translation_map.json')
            if not os.path.exists(proj_path):
                # Автоматично копіюємо з папки плагіна або створюємо порожній
                plugin_map_path = str(user_plugin_file_or_shipped(os.path.basename(self.data_dir), 'translation_map.json'))
                try:
                    if os.path.exists(plugin_map_path):
                        import shutil
                        shutil.copy2(plugin_map_path, proj_path)
                        log_info(f"Copied default translation_map.json from plugin to project: {proj_path}")
                    else:
                        with open(proj_path, 'w', encoding='utf-8') as f:
                            f.write("{}")
                        log_info(f"Created empty translation_map.json in project: {proj_path}")
                except Exception as e:
                    log_warning(f"Failed to copy/create translation_map.json in project: {e}")
            path = proj_path
        else:
            path = str(user_plugin_file_or_shipped(os.path.basename(self.data_dir), 'translation_map.json'))

        try:
            mtime = os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            mtime = 0

        if path != self._last_map_path or mtime != self._last_map_mtime:
            self._last_map_path = path
            self._last_map_mtime = mtime
            self.translation_map = {}
            self.reverse_translation_map = {}
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        raw_map = json.loads(f.read())
                        self.translation_map = {}
                        for k, v in raw_map.items():
                            # Accept synthetic keys "#g{idx}" (empty-glyph mappings) as-is
                            if k.startswith("#g") or v.startswith("#g"):
                                self.translation_map[k] = v
                            elif len(k) == 1 and len(v) == 1:
                                self.translation_map[k] = v
                                
                        # Rebuild reverse map only from normal (non-synthetic) entries
                        self.reverse_translation_map = {
                            v: k for k, v in self.translation_map.items()
                            if not k.startswith("#g") and not v.startswith("#g")
                        }
                    log_info(f"Loaded {len(self.translation_map)} translation characters mappings from {path}")
                except Exception as e:
                    log_warning(f"Error loading translation_map.json from {path}: {e}")

    def decode_string_with_mapping(self, s: str) -> str:
        """Decode CP1252 string (with active umlauts) into Ukrainian letters."""
        self.load_translation_map()
        result = []
        for char in s:
            # 1. Try normal reverse translation mapping
            decoded = self.reverse_translation_map.get(char)
            if decoded:
                result.append(decoded)
                continue
                
            # 2. Try synthetic reverse mapping: check if ord(char) corresponds to a synthetic key
            synth_key = f"#g{ord(char) - 1}"
            decoded_synth = self.translation_map.get(synth_key)
            if decoded_synth:
                result.append(decoded_synth)
                continue
                
            result.append(char)
        return "".join(result)

    def encode_string_with_mapping(self, s: str) -> str:
        """Encode Ukrainian letters back into CP1252 characters for BMG compatibility."""
        self.load_translation_map()
        result = []
        for char in s:
            # 1. Get mapped value
            val = self.translation_map.get(char, char)
            
            # 2. If it's a synthetic empty-glyph mapping like "#g224", encode as character with code 225 (glyph_idx + 1)
            if val.startswith("#g"):
                try:
                    glyph_idx = int(val[2:])
                    val = chr(glyph_idx + 1)
                except Exception as exc:
                    log_debug(f"rules.GameRules.encode_string_with_mapping: ignored {exc!r}")
            result.append(val)
        return "".join(result)

    def msg_to_editor_text(self, bmg_msg: Any) -> str:
        """Convert BMG message parts to editor representation."""
        parts = []
        for item in bmg_msg.parts:
            if isinstance(item, str):
                parts.append(self.decode_string_with_mapping(item))
            elif isinstance(item, dict) and item.get("type") == "escape":
                esc_type = item.get("escape_type")
                hex_data = item.get("data", "")
                parts.append(f"{{escape:{esc_type}:{hex_data}}}")
        return "".join(parts)

    def editor_text_to_msg_content(self, text: str) -> list:
        """Convert editor representation back to BMG message parts list."""
        content = []
        pattern = r'(\{escape:\d+:[0-9a-fA-F]*\})'
        tokens = re.split(pattern, text)
        for token in tokens:
            if not token:
                continue
            match = re.match(r'\{escape:(\d+):([0-9a-fA-F]*)\}', token)
            if match:
                esc_type = int(match.group(1))
                hex_data = match.group(2)
                content.append({
                    "type": "escape",
                    "escape_type": esc_type,
                    "data": hex_data
                })
            else:
                content.append(self.encode_string_with_mapping(token))
        return content

    def load_data_from_json_obj(self, json_obj: Any) -> Tuple[List[List[str]], Optional[Dict[str, str]]]:
        """Load data from json obj."""
        if not isinstance(json_obj, bytes):
            # Fallback to standard BaseGameRules logic if not binary
            return super().load_data_from_json_obj(json_obj)

        log_info("Parsing BMG binary data in zelda_bmg plugin...")
        from .bmg_tool import BMGFile
        
        bmg = BMGFile()
        try:
            bmg.load(json_obj)
        except Exception as e:
            log_warning(f"Error parsing BMG in plugin: {e}")
            return [], {}

        self.last_loaded_bmg = bmg
        
        strings_list = []
        block_names = {}
        
        for idx, msg in enumerate(bmg.messages):
            strings_list.append(self.msg_to_editor_text(msg))
            msg_id = getattr(msg, 'id', idx)
            block_names[str(idx)] = f"Message ID: {msg_id} (Idx {idx})"

        log_info(f"Loaded {len(strings_list)} messages from BMG.")
        return [strings_list], block_names

    def save_data_to_json_obj(self, data: list, block_names: dict) -> Any:
        """Save data to json obj."""
        try:
            log_debug(f"zelda_bmg: save_data_to_json_obj called. data type={type(data)}, len={len(data) if data else 0}", category="file_ops")
            if data and len(data) > 0:
                log_debug(f"zelda_bmg: data[0] type={type(data[0])}, len={len(data[0]) if hasattr(data[0], '__len__') else 'N/A'}", category="file_ops")
            if not data or not isinstance(data[0], list):
                log_warning("zelda_bmg: save_data_to_json_obj early exit because data is empty or data[0] is not a list!", category="file_ops")
                return b""

            strings_list = data[0]
            from .bmg_tool import BMGFile, BMGMessage

            bmg = self.last_loaded_bmg
            if not bmg:
                # Fallback if no file was previously loaded
                bmg = BMGFile()
                bmg.endianness = '>'
                bmg.encoding = 'cp1252'
                bmg.id = 0

            new_messages = []
            for idx, text in enumerate(strings_list):
                orig_msg = bmg.messages[idx] if bmg and idx < len(bmg.messages) else None
                msg_id = getattr(orig_msg, 'id', idx) if orig_msg else idx
                info = getattr(orig_msg, 'info', b'\x00\x00\x00\x00') if orig_msg else b'\x00\x00\x00\x00'
                is_null = getattr(orig_msg, 'is_null', False) if orig_msg else False
                
                msg = BMGMessage(info=info, parts=self.editor_text_to_msg_content(text), is_null=is_null)
                # Only files with a MID1 section carry ids; an id here would add one.
                if orig_msg is None or hasattr(orig_msg, 'id'):
                    msg.id = msg_id
                msg.shares_null = getattr(orig_msg, 'shares_null', False)
                new_messages.append(msg)

            bmg.messages = new_messages

            out_bytes = bmg.save()
            log_info(f"Successfully packed {len(new_messages)} messages into BMG binary.", category="file_ops")
            return out_bytes
        except Exception as e:
            log_error(f"Error packing BMG in plugin: {e}", exc_info=True, category="file_ops")
            return b""

    # ── AI translation flow context (TP message flow FLW1/FLI1) ──────────────

    def _make_flow_msg_label(self, bmg):
        """Label callable: message index -> '[msg ID] "text snippet"'."""
        def label(msg_index: int) -> str:
            try:
                msg = bmg.messages[msg_index]
            except Exception:
                return f"line #{msg_index}"
            msg_id = getattr(msg, "id", msg_index)
            try:
                text = self.msg_to_editor_text(msg)
            except Exception:
                text = ""
            text = re.sub(r'\{[^}]*\}', "", str(text)).replace("\n", " / ").strip()
            if len(text) > 90:
                text = text[:90] + "…"
            return f'[msg {msg_id}] "{text}"'
        return label

    def _get_flow_actor_map(self):
        cached = getattr(self, "_flow_actor_map", None)
        if cached is None:
            from .msg_flow import load_flow_actor_map
            cached = load_flow_actor_map(self.data_dir)
            self._flow_actor_map = cached
        return cached

    def _flow_context_from_bmg_cached(self, bmg, cache_key, resource_name=None):
        from .msg_flow import actor_map_for_bmg, flow_context_from_bmg
        cache = getattr(self, "_flow_ctx_cache", None)
        if cache is None:
            cache = {}
            self._flow_ctx_cache = cache
        if cache_key in cache:
            return cache[cache_key]
        ctx = None
        try:
            actor_map = actor_map_for_bmg(self._get_flow_actor_map(), resource_name)
            ctx = flow_context_from_bmg(
                bmg,
                msg_label=self._make_flow_msg_label(bmg),
                actor_map=actor_map,
            )
        except Exception as e:
            log_debug(f"zelda_bmg: failed to build flow context: {e}")
        cache[cache_key] = ctx
        if len(cache) > 64:
            cache.pop(next(iter(cache)))
        return ctx

    # How long a resolved (block -> parsed BMG) entry is trusted before the
    # file is re-checked on disk. Width checks and gutter painting hit this
    # many times per frame, so the hot path must be dict-lookup cheap.
    _BMG_CACHE_TTL_SECONDS = 2.0

    def _get_bmg_for_block(self, block_idx):
        """Resolve and parse the BMG file behind a data block.

        Returns (bmg, cache_key, resource_name); falls back to the most
        recently loaded BMG (single-file workflows, tests).

        Hot-path safe: results are cached per block with a short TTL, and the
        file is only read/parsed when its mtime (or archive member) changes.
        """
        import time

        block_cache = getattr(self, "_bmg_block_resolve_cache", None)
        if block_cache is None:
            block_cache = {}
            self._bmg_block_resolve_cache = block_cache

        now = time.monotonic()
        cached = block_cache.get(block_idx)
        if cached is not None and now - cached[0] < self._BMG_CACHE_TTL_SECONDS:
            return cached[1], cached[2], cached[3]

        bmg = None
        cache_key = None
        resource_name = None
        try:
            pm = getattr(self.mw, 'project_manager', None)
            block_map = getattr(self.mw, 'block_to_project_file_map', {}) or {}
            proj_idx = block_map.get(block_idx, block_idx)
            blocks = pm.project.blocks if pm and getattr(pm, 'project', None) else []
            if isinstance(proj_idx, int) and 0 <= proj_idx < len(blocks):
                block = blocks[proj_idx]
                meta = getattr(block, 'metadata', {}) or {}
                if meta.get('is_archive_member'):
                    arc = meta.get('archive_rel_path')
                    inner = meta.get('archive_file_name')
                    resource_name = inner
                    # archive members can't be cheaply revalidated; key by
                    # member identity and rely on the TTL for freshness
                    cache_key = f"arc:{arc}:{inner}"
                    bmg = self._load_bmg_cached(
                        cache_key,
                        lambda: pm.get_archive_container(arc, is_translation=False).read_file(inner))
                else:
                    path = pm.get_absolute_path(block.source_file)
                    if path and os.path.exists(path):
                        resource_name = os.path.basename(path)
                        # stat only (no read) to build the cache key
                        cache_key = f"file:{path}:{os.stat(path).st_mtime_ns}"
                        bmg = self._load_bmg_cached(
                            cache_key,
                            lambda: open(path, 'rb').read())
        except Exception as e:
            log_debug(f"zelda_bmg: BMG file resolution failed for block {block_idx}: {e}")

        if bmg is None:
            # Fallback: the most recently loaded BMG (single-file workflows, tests)
            if self.last_loaded_bmg is not None:
                bmg = self.last_loaded_bmg
                cache_key = f"last:{id(bmg)}"
                resource_name = None
            else:
                cache_key = None
                resource_name = None

        block_cache[block_idx] = (now, bmg, cache_key, resource_name)
        # one entry per data block; must hold the whole project or startup
        # (which walks every block) thrashes into constant re-parsing
        if len(block_cache) > 8192:
            block_cache.pop(next(iter(block_cache)))
        return bmg, cache_key, resource_name

    def _load_bmg_cached(self, cache_key, read_bytes):
        """Parse a BMG only when the cache key is new; read lazily."""
        from .bmg_tool import BMGFile
        bmg_cache = getattr(self, "_bmg_block_cache", None)
        if bmg_cache is None:
            bmg_cache = {}
            self._bmg_block_cache = bmg_cache
        if cache_key in bmg_cache:
            return bmg_cache[cache_key]
        try:
            raw = read_bytes()
        except Exception:
            return None
        bmg = BMGFile()
        try:
            bmg.load(raw)
        except Exception:
            return None
        bmg_cache[cache_key] = bmg
        # parsed BMGs are small (KBs); the cache must fit every file of the
        # project at once, otherwise per-string window-kind lookups evict and
        # re-read/re-parse files in a loop during startup
        if len(bmg_cache) > 1024:
            bmg_cache.pop(next(iter(bmg_cache)))
        return bmg

    def _get_flow_context_for_block(self, block_idx):
        """Resolve the BMG file behind a data block and build its dialogue-flow
        context (cached by file path + mtime)."""
        bmg, cache_key, resource_name = self._get_bmg_for_block(block_idx)
        if bmg is None:
            return None
        return self._flow_context_from_bmg_cached(bmg, cache_key, resource_name)

    def get_ai_flow_context_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """Per-line dialogue-flow context for the AI translation prompt."""
        ctx = self._get_flow_context_for_block(block_idx)
        if ctx is None:
            return None
        try:
            return ctx.context_for_message(int(string_idx))
        except (TypeError, ValueError):
            return None

    def get_ai_flow_group_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """The conversation (flow entry) of a line, unique across blocks."""
        ctx = self._get_flow_context_for_block(block_idx)
        if ctx is None:
            return None
        try:
            flow_id = ctx.group_for_message(int(string_idx))
        except (TypeError, ValueError):
            return None
        return None if flow_id is None else f"{block_idx}:{flow_id}"

    def get_ai_flow_overview(self, block_idx: int, string_indices) -> Optional[str]:
        """Conversation outlines covering the given lines, for the AI prompt."""
        ctx = self._get_flow_context_for_block(block_idx)
        if ctx is None:
            return None
        try:
            indices = [int(i) for i in string_indices]
        except (TypeError, ValueError):
            return None
        return ctx.overview_for_messages(indices)

    def _get_stage_scene_data(self):
        """Lazily load (and cache) the generated stage_scene_data.json."""
        cached = getattr(self, "_stage_scene_data", None)
        if cached is None:
            from .stage_data import load_stage_scene_data
            cached = load_stage_scene_data(self.data_dir)
            self._stage_scene_data = cached
        return cached

    def _get_msg_group_for_block(self, block_idx):
        """Message-resource group (bmgres<N>) behind a block, from the archive
        path (``.../bmgres3.arc``). None for loose zel_XX.bmg files."""
        try:
            pm = getattr(self.mw, 'project_manager', None)
            block_map = getattr(self.mw, 'block_to_project_file_map', {}) or {}
            proj_idx = block_map.get(block_idx, block_idx)
            blocks = pm.project.blocks if pm and getattr(pm, 'project', None) else []
            if isinstance(proj_idx, int) and 0 <= proj_idx < len(blocks):
                meta = getattr(blocks[proj_idx], 'metadata', {}) or {}
                arc = meta.get('archive_rel_path') or ''
                m = re.search(r"bmgres(\d+)", str(arc))
                if m:
                    return int(m.group(1))
        except Exception as e:
            log_debug(f"zelda_bmg: msg_group resolution failed for block {block_idx}: {e}")
        return None

    def get_scene_context_for_string(self, block_idx: int, string_idx: int) -> Dict[str, Any]:
        """Game-truth scene evidence for the Story Timeline window (see base class).

        Combines the block's message resource (bmgres group), the FLW1/FLI1 flow
        that reaches this line (its owning NPC-class candidates + a per-line
        conversation summary), and the stage arcs that load that message group
        (candidate locations). Speaker candidates from unscoped flow_actors.json
        are ambiguous by design and clearly labelled as such.
        """
        result: Dict[str, Any] = {}
        try:
            _, _, resource_name = self._get_bmg_for_block(block_idx)
        except Exception:
            resource_name = None
        if resource_name:
            result["resource"] = resource_name

        msg_group = self._get_msg_group_for_block(block_idx)
        if msg_group is not None:
            result["msg_group"] = msg_group
            result["bmgres"] = f"bmgres{msg_group}"

        # Flow: which conversation(s) reach this line, owning actor candidates,
        # and the compact per-line context.
        ctx = self._get_flow_context_for_block(block_idx)
        if ctx is not None:
            try:
                sidx = int(string_idx)
            except (TypeError, ValueError):
                sidx = None
            if sidx is not None:
                flow_ids = ctx.flows_for_message(sidx)
                if flow_ids:
                    result["flow_ids"] = flow_ids
                    actor_map = self._get_flow_actor_map()
                    candidates: List[str] = []
                    for fid in flow_ids:
                        for actor in (actor_map.get(fid, {}) or {}).get("actors", []) or []:
                            if actor not in candidates:
                                candidates.append(actor)
                    if candidates:
                        result["candidate_actors"] = candidates
                summary = ctx.context_for_message(sidx)
                if summary:
                    result["flow_summary"] = summary

        # Stage arcs that load this message group -> candidate locations.
        if msg_group is not None:
            doc = self._get_stage_scene_data()
            stages = doc.get("stages", {})
            telop = doc.get("telop_data", {})
            names = [s for s, rec in stages.items() if rec.get("msg_group") == msg_group]
            if names:
                loc = {"count": len(names), "stages": sorted(names)}
                titles = sorted({
                    code for code, tno in telop.items()
                    if any(code and (code in s or s in code) for s in names)
                })
                if titles:
                    loc["telop_codes"] = titles
                result["location_candidates"] = loc

        return result

    def get_display_name(self) -> str:
        """Get the display name."""
        return "Zelda: Twilight Princess"

    def get_spellcheck_ignore_pattern(self) -> str:
        # Ignore curly braces {...} which are used for tags and escape sequences
        """Get the spellcheck ignore pattern."""
        return r'\{[^}]*\}'

    def get_editor_page_size(self) -> int:
        """Get the editor page size."""
        return 1

    def process_pasted_segment(self,
                                segment_to_insert: str,
                                original_text_for_tags: str,
                                editor_player_tag_const: str) -> Tuple[str, str, str]:
        """Process pasted segment."""
        from utils.utils import clean_spaces
        cleaned_segment = clean_spaces(segment_to_insert)
        return process_segment_tags_aggressively_zbmg(
            cleaned_segment,
            original_text_for_tags,
            editor_player_tag_const
        )

    def calculate_string_width_override(self, text: str, font_map: dict, default_char_width: int = 6) -> Optional[int]:
        """Measure the visible result of BMG tags, including 24px icons."""
        if not font_map:
            default_char_width = 10
        icon_sequences = getattr(self.mw, 'icon_sequences', [])
        from utils.utils import calculate_string_width
        clean_text, _, scales, icons = self.prepare_preview_glyph_text(text)
        icons = icons or {}
        scales = scales or [1.0] * len(clean_text)
        total = 0.0
        for index, char in enumerate(clean_text):
            scale = scales[index] if index < len(scales) else 1.0
            if index in icons:
                total += float(icons[index].get("width", self.escape_catalog.icon_width)) * scale
            else:
                total += calculate_string_width(
                    char, font_map, default_char_width, icon_sequences=icon_sequences
                ) * scale
        return int(round(total))

    def prepare_preview_glyph_text(self, text: str) -> Tuple[str, Optional[List[Optional[str]]], Optional[List[float]], Optional[Dict[int, Dict[str, Any]]]]:
        """Convert editor text into renderable text + per-char colors and scales
        for the visual preview, mimicking the TP message processor:
          - dynamic name escape tags are substituted with their runtime names
            (Link / Epona), like the game does when building a message;
          - color tags ({escape:255:0000XX} / {color:*} / {COLOR_*}) switch the
            active text color using the original game's color table
            (d_msg_class.cpp, getFontCCColorTable);
          - scale tags ({escape:255:0001XXXX} / {scale:NNN}, percent) switch the
            active text scale (do_scale); like in game, a scale above 1.0 resets
            back to 1.0 at the end of the line (do_character newline handling);
          - icon tags (buttons, arrows, targets, hearts... — everything drawn by
            do_outfont) are replaced with a U+FFFC placeholder plus a drawing
            spec so the preview can render them at the game's 24px icon size;
          - all remaining {...} tags are dropped from the rendered text.

        Returns (clean_text, colors|None, scales|None, icons|None) where icons
        maps character index in clean_text -> icon drawing spec dict.
        """
        # Convert both canonical aliases ({GC:A}, {pause:10f}, ...) and legacy
        # project aliases ({(A)}, {pause}, ...) to raw escape form first so a
        # single parsing path handles preview and width semantics losslessly.
        raw = self.convert_editor_text_to_data(str(text))
        for tag, name in self.get_dynamic_name_tags().items():
            raw = raw.replace(tag, name)

        out_chars: List[str] = []
        out_colors: List[Optional[str]] = []
        out_scales: List[float] = []
        out_icons: Dict[int, Dict[str, Any]] = {}
        current_color: Optional[str] = None
        current_scale = 1.0
        has_color = False
        has_scale = False
        pos = 0
        tag_re = re.compile(r'\{[^}]*\}')

        def append_preview_text(value: str) -> None:
            """Append a semantic runtime/literal substitution with active styling."""
            nonlocal current_scale
            for preview_char in value:
                out_chars.append(preview_char)
                out_colors.append(current_color)
                out_scales.append(current_scale)
                if preview_char == '\n' and current_scale > 1.0:
                    current_scale = 1.0

        while pos < len(raw):
            m = tag_re.match(raw, pos)
            if m:
                tag = m.group(0)
                any_m = _ESCAPE_ANY_RE.fullmatch(tag)
                tag_spec = (self.escape_catalog.get_spec(int(any_m.group(1)), any_m.group(2))
                            if any_m else None)
                argument = any_m.group(2)[4:] if any_m else ""
                color_idx = None
                if tag_spec is not None and tag_spec.render == "color":
                    if len(argument) >= 2:
                        color_idx = int(argument[:2], 16)
                    else:
                        pos = m.end()
                        continue
                else:
                    name_m = _COLOR_TAG_RE.fullmatch(tag)
                    if name_m:
                        color_idx = self.color_names.get(name_m.group(1).lower())
                if color_idx is not None:
                    current_color = self.color_table.get(color_idx)
                    if current_color:
                        has_color = True
                    pos = m.end()
                    continue

                percent = None
                if tag_spec is not None and tag_spec.render == "scale":
                    percent = self.scale_percent(tag_spec, argument)
                    if percent is None:
                        pos = m.end()
                        continue
                else:
                    friendly_m = _SCALE_TAG_RE.fullmatch(tag)
                    if friendly_m:
                        percent = int(friendly_m.group(1))
                if percent is not None and percent > 0:
                    current_scale = percent / 100.0
                    if current_scale != 1.0:
                        has_scale = True
                    pos = m.end()
                    continue

                # Icon tags (do_outfont): replace with a placeholder character
                # carrying a drawing spec; advance = 24px like in game
                if any_m:
                    group = int(any_m.group(1))
                    data = any_m.group(2)
                    code = int(data[:4], 16)
                    spec = self.escape_catalog.icon_specs.get((group, code))
                    if spec is not None:
                        out_chars.append('\ufffc')
                        out_colors.append(current_color)
                        out_scales.append(current_scale)
                        icon_spec = dict(spec)
                        icon_spec.setdefault("width", self.escape_catalog.icon_width)
                        out_icons[len(out_chars) - 1] = icon_spec
                        pos = m.end()
                        continue

                    if tag_spec is not None:
                        if tag_spec.render in {"text", "dynamic"}:
                            append_preview_text(tag_spec.preview_text)
                        # Control and ruby tags affect game state/layout but do
                        # not produce a standalone visible glyph here.
                        pos = m.end()
                        continue

                # any other tag is just dropped from the rendered text
                pos = m.end()
                continue

            char = raw[pos]
            out_chars.append(char)
            out_colors.append(current_color)
            out_scales.append(current_scale)
            if char == '\n' and current_scale > 1.0:
                # game rule: enlarged text reverts to normal size on newline
                current_scale = 1.0
            pos += 1

        return ("".join(out_chars),
                (out_colors if has_color else None),
                (out_scales if has_scale else None),
                (out_icons if out_icons else None))

    def scale_percent(self, spec: Any, argument: str) -> Optional[int]:
        """Text scale in percent carried by a scale tag's argument hex, or None.

        TP stores a u16 percent (``0096`` = 150%)."""
        if len(argument) < 4:
            return None
        return int(argument[:4], 16)

    def get_message_attributes(self, block_idx: int, string_idx: int) -> Optional[Dict[str, int]]:
        """Decoded INF1 attributes of a message (window kind, speaker SE,
        camera, animations...), or None if the message can't be resolved."""
        from .window_kinds import decode_message_attributes
        try:
            string_idx = int(string_idx)
        except (TypeError, ValueError):
            return None
        bmg, _, _ = self._get_bmg_for_block(block_idx)
        if bmg is None:
            return None
        messages = getattr(bmg, "messages", None) or []
        if not (0 <= string_idx < len(messages)):
            return None
        return decode_message_attributes(getattr(messages[string_idx], "info", b""))

    def should_auto_match_story_context(self, block_idx: int, string_idx: int) -> bool:
        """Keep non-dialogue boss captions out of automatic script matching."""
        attrs = self.get_message_attributes(block_idx, string_idx)
        return not attrs or attrs.get("fuki_kind") != 19

    def get_translation_context_for_string(self, block_idx: int, string_idx: int) -> Dict[str, Any]:
        """Expose the BMG window kind as translation and glossary semantics."""
        attrs = self.get_message_attributes(block_idx, string_idx)
        if not attrs:
            return {}

        fuki_kind = attrs.get("fuki_kind")
        context: Dict[str, Any] = {
            "window_type": self.get_preview_window_style(block_idx, string_idx).get(
                "kind_name", f"Window kind {fuki_kind}"
            ),
        }
        try:
            layout_class = (self.get_string_layout(block_idx, string_idx) or {}).get("layout_class")
        except Exception:
            layout_class = None  # a rules object without window layouts (tests): the engine guesses
        if layout_class:
            context["layout_class"] = layout_class
        if fuki_kind == 19:
            context.update({
                "content_role": "BossName",
                "glossary_section": "Boss Names",
                "force_glossary": True,
                # The engine knows nothing about boss cards: it inserts this text
                # verbatim and suppresses the speaker because we say so here.
                "has_speaker": False,
                "role_instruction": (
                    'BOSS NAMES: An item with "content_role": "BossName" is a standalone '
                    "in-game boss title/name card, not spoken dialogue. Translate it "
                    "consistently as a proper boss name/title and preserve its line structure."
                ),
            })
        return context

    # Window kinds whose message text IS a name the glossary wants, with the
    # section it belongs in. 12 = location plate, 19 = boss name card: in both
    # the whole message is the name, nothing to parse out.
    _NAME_CARD_KINDS = {12: "Places", 19: "Boss Names"}
    _ITEM_WINDOW_KIND = 9

    # Windows that are not one character speaking to another: subtitles and
    # staff credits (1, 5, 7), wooden/stone signs (2, 6), item windows (9),
    # location plates (12), howling stones (17) and boss cards (19).
    # Kind 15 is Talk with kanban pagination (isKanbanMessage), so it stays
    # conversational for speaker/addressee like other Talk dialogue.
    _NON_CONVERSATIONAL_KINDS = {1, 2, 5, 6, 7, 9, 12, 17, 19}

    # Of those, the ones with no speaker at all: wooden/stone signs (2, 6),
    # staff credits (7), item windows (9), location plates (12), howling
    # stones (17) and boss cards (19). Subtitles (1, 5) are excluded --
    # somebody IS speaking there, we just cannot say who yet. Kind 15 is
    # real Talk dialogue, so it is not System.
    _SYSTEM_VOICE_KINDS = {2, 6, 7, 9, 12, 17, 19}
    _SYSTEM_SPEAKER = "System"

    # Prefix for a voice id we could not put a name to. Deliberately not a
    # plausible character name, and free of '#' since the glossary normalises
    # that away.
    _UNNAMED_VOICE_PREFIX = "Voice "

    # Window kinds the game reserves for one speaker (window_kinds.py): 13 is
    # Midna's box with her cyan text and blue halo, 8 the light spirits' with
    # their bright yellow one.
    _WINDOW_SPEAKERS = {13: "Midna", 8: "Light Spirit"}

    def get_capabilities(self) -> Set[str]:
        """Reads terms and speakers from the game's data, and lore from the wiki.

        ``message_window_preview`` opts the BFN preview into TP window chrome
        (kind switcher, dump frames, per-kind pagination). Other plugins stay
        on the generic preview until they advertise the same capability.
        """
        return {
            "glossary_seed",
            "external_lore",
            "external_reference",
            "speaker_attribution",
            "message_window_preview",
        }

    # The player character every NPC talk flow is aimed at. TP's talk flows are
    # built per-NPC and fire when Link speaks to them, so an NPC line inside one
    # is addressed to him by construction.
    _PLAYER_CHARACTER = "Link"

    def _get_flow_speaker_index(self):
        """``(msg_group, flow_node) -> NPC placement name``, built once."""
        index = getattr(self, "_flow_speaker_index_cache", None)
        if index is None:
            from .stage_data import flow_speaker_index

            try:
                index = flow_speaker_index(self._get_stage_scene_data())
            except Exception as exc:
                log_debug(f"ZeldaBmg: flow speaker index failed: {exc}")
                index = {}
            self._flow_speaker_index_cache = index
        return index

    def _placement_names(self) -> Set[str]:
        """Every actor placement name this plugin can return, built once."""
        cached = getattr(self, "_placement_name_cache", None)
        if cached is None:
            cached = {
                str(name) for name in self._get_flow_speaker_index().values() if name
            }
            self._placement_name_cache = cached
        return cached

    def is_placeholder_speaker(self, name: str) -> bool:
        """Whether this is the game's own spelling rather than a display name.

        Placement names are how ``room.dzr`` labels an actor -- CLERK_B, GER_A,
        GERD_1, YKW -- and an unnamed voice code is a bank index. Both group a
        character's lines correctly and tell a reader nothing, so both are worth
        replacing with whatever a marked-up script calls them.

        Midna, the light spirits and System are the exceptions: those are names
        this plugin chose to show, and System is not a character at all -- a
        script line must never be voted onto the game's own narration.
        """
        text = str(name or "").strip()
        if not text or text == self._SYSTEM_SPEAKER:
            return False
        if text in self._WINDOW_SPEAKERS.values():
            return False
        if text.startswith(self._UNNAMED_VOICE_PREFIX):
            return True
        return text in self._placement_names()

    def get_speaker_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """The NPC who holds this line's conversation, from the game's own data.

        TP does not hardcode who speaks what: ``daNpc*::getFlowNodeNo()`` returns
        ``home.angle.x``, the X rotation of the NPC's placement record in
        ``room.dzr``. So the room's actor list is the map from a dialogue flow
        to the character who holds it, and stage_scene_data.json carries it,
        scoped by the stage's message group.

        Returns the placement name as the game spells it ("Bou", "Kolin"); the
        glossary is what turns that into a display name. None whenever the line
        is reached by more than one conversation, or its flow has no single
        owning NPC.
        """
        # Windows that nobody speaks: a sign, an item pickup, a location plate,
        # the credits. Attributing them to a character would be wrong, but they
        # are not unknown either -- the game itself is talking.
        attrs = self.get_message_attributes(block_idx, string_idx)
        kind = attrs.get("fuki_kind") if attrs else None
        if kind in self._SYSTEM_VOICE_KINDS:
            return self._SYSTEM_SPEAKER
        # Some windows belong to one character: the game draws Midna's box only
        # for Midna. That beats every other route, including a voice id, because
        # the window IS the character.
        if kind in self._WINDOW_SPEAKERS:
            return self._WINDOW_SPEAKERS[kind]

        msg_group = self._get_msg_group_for_block(block_idx)
        ctx = self._get_flow_context_for_block(block_idx)
        if msg_group is not None and ctx is not None:
            try:
                flow_ids = ctx.flows_for_message(int(string_idx))
            except Exception:
                flow_ids = []
            if len(flow_ids) == 1:
                owner = self._get_flow_speaker_index().get(
                    (int(msg_group), int(flow_ids[0]))
                )
                if owner:
                    return owner

        # Second route, and the only one that reaches cutscenes: the message's
        # own speaker id. Cinematic lines are played by JStudio demos and have no
        # talk flow, but they still carry the byte that picks the character's
        # voice.
        by_voice = self._speaker_from_voice_id(block_idx, string_idx)
        if by_voice:
            return by_voice

        # Nobody's voice, and no conversation anywhere reaches it. The game
        # never shows this line by talking to someone -- it is put on screen by
        # code, so it is the game speaking: "You cannot use the Gale Boomerang
        # in this room", an item description, a prompt. A line that IS reachable
        # stays unattributed instead: that one is real dialogue we simply cannot
        # place yet.
        if ctx is not None:
            try:
                if not ctx.flows_for_message(int(string_idx)):
                    return self._SYSTEM_SPEAKER
            except Exception as exc:
                log_debug(f"rules.GameRules.get_speaker_for_string: ignored {exc!r}")
        return None

    def _speaker_from_voice_id(self, block_idx: int, string_idx: int) -> Optional[str]:
        """The character behind this message's se_speaker byte.

        A voice id selects one character's voice bank, so every line carrying the
        same id is the same speaker even when we have no name for them. An id we
        could not name still gets a stable identity of its own rather than being
        thrown in with the unattributed: that groups all of its lines together,
        which is what makes naming it later a single decision instead of one per
        line. The label says plainly that it is a code, not a name.
        """
        attrs = self.get_message_attributes(block_idx, string_idx)
        if not attrs:
            return None
        speaker_id = attrs.get("se_speaker") or 0
        if not speaker_id:
            return None
        entry = self._get_speaker_id_table().get(str(int(speaker_id)))
        name = (entry or {}).get("name")
        return name or f"{self._UNNAMED_VOICE_PREFIX}{int(speaker_id)}"

    def _get_speaker_id_table(self) -> Dict[str, Any]:
        """``se_speaker -> {name, votes, agreement}``, shipped with the plugin."""
        table = getattr(self, "_speaker_id_table_cache", None)
        if table is None:
            try:
                table = self._get_stage_scene_data().get("speaker_ids") or {}
            except Exception as exc:
                log_debug(f"ZeldaBmg: speaker id table failed: {exc}")
                table = {}
            self._speaker_id_table_cache = table
        return table

    def get_addressee_for_string(self, block_idx: int, string_idx: int,
                                 speaker: Optional[str] = None) -> Optional[str]:
        """Who an NPC talk line is spoken to.

        Answers only for talk-box windows that belong to a conversation with one
        known owning character. Cutscene subtitles are excluded on purpose: those
        are the scenes where two NPCs address each other and the owner of the
        flow says nothing about who is being spoken to.

        Returns None whenever it cannot be told. A confidently wrong addressee
        would push the translation into the wrong register.
        """
        attrs = self.get_message_attributes(block_idx, string_idx)
        if not attrs or attrs.get("fuki_kind") in self._NON_CONVERSATIONAL_KINDS:
            return None

        owner = self._conversation_owner(block_idx, string_idx)
        if not owner:
            return None

        # The owning NPC is talking -> it is talking to the player. Somebody
        # else is talking inside the NPC's flow -> they are talking to the NPC.
        current = (speaker or "").strip()
        if current and current.casefold() != owner.casefold():
            return owner
        return self._PLAYER_CHARACTER

    def _conversation_owner(self, block_idx: int, string_idx: int) -> Optional[str]:
        """The single reviewed character owning this line's conversation.

        Ambiguity is refused: a line reached by several conversations, or a
        conversation whose actor was never resolved to a human-readable name,
        yields nothing.
        """
        index = self._get_flow_context_for_block(block_idx)
        if index is None:
            return None
        try:
            flow_ids = index.flows_for_message(string_idx)
        except Exception:
            return None
        if len(flow_ids) != 1:
            return None
        entry = (self._get_flow_actor_map() or {}).get(flow_ids[0]) or {}
        character = str(entry.get("character") or "").strip()
        return character or None

    def get_external_lore(self, term: str) -> Optional[str]:
        """Look ``term`` up in Zelda Wiki, in English, as published.

        Translating the result belongs to the caller: this plugin knows where
        Zelda lore lives, not which language the project targets.
        """
        from .wiki import lookup

        return lookup(term)

    def get_external_reference_url(self, term: str) -> Optional[str]:
        """Return a Zelda Wiki search or reference URL for ``term``."""
        from .wiki import reference_url

        return reference_url(term)

    def supports_reference_patch(self) -> bool:
        """Zelda BMG supports loading external reference translation patches (e.g. GC/Wii RU patch)."""
        return True

    def get_reference_language_label(self) -> str:
        """Return the UI display label for the reference translation tab."""
        return "Russian (RU)"

    def load_reference_patch(
        self, patch_path: str, block_names: Optional[List[str] | Dict[str, str]] = None
    ) -> Dict[Tuple[int, int], str]:
        """Load and parse reference translation files from a folder or file for Zelda BMG."""
        from .reference import load_zelda_bmg_reference_patch

        return load_zelda_bmg_reference_patch(
            patch_path, block_names=block_names, game_rules=self
        )

    def load_multi_reference(
        self, patch_path: str, block_names: Optional[List[str] | Dict[str, str]] = None
    ) -> Dict[str, Dict[Tuple[int, int], str]]:
        """Load and parse reference translation files for multiple languages from an unpacked ROM or folder."""
        from .reference import load_zelda_bmg_multi_reference

        return load_zelda_bmg_multi_reference(
            patch_path, block_names=block_names, game_rules=self
        )

    def reference_worker_rules(self):
        """Rules for a reference parse on a worker thread, and the window copy they read: (rules, window).

        The same game with its own copy of the tag mapping. The parse registers aliases into that copy; the host copies
        them into the editor's mapping on the window's thread (ReferenceManager.adopt_aliases). Build this on the
        window's thread.
        """
        window = _ParseWindow(self.mw)
        return GameRules(main_window_ref=window), window

    def get_glossary_seed_entries(self) -> List[Dict[str, Any]]:
        """Terms TP names itself: location plates, boss cards, item windows.

        These need no AI pass -- the game already separated them into their own
        window kinds. Descriptions stay empty except where the item window
        supplies one, so the describe pass still has work to do.
        """
        from utils.utils import remove_all_tags

        data = getattr(getattr(self.mw, "data_store", None), "data", None)
        if not isinstance(data, list):
            return []

        seeds: List[Dict[str, Any]] = []
        seen: Set[str] = set()
        for block_idx, block in enumerate(data):
            if not isinstance(block, (list, tuple)):
                continue
            for string_idx, value in enumerate(block):
                attrs = self.get_message_attributes(block_idx, string_idx)
                if not attrs:
                    continue
                kind = attrs.get("fuki_kind")
                section = self._NAME_CARD_KINDS.get(kind)
                if section is None and kind != self._ITEM_WINDOW_KIND:
                    continue

                text = remove_all_tags("" if value is None else str(value)).strip()
                if not text:
                    continue

                if section is not None:
                    term, description = " ".join(text.split()), ""
                else:
                    term = self._item_name_in(str(value))
                    description = " ".join(text.split())
                    section = "Items"
                if not term:
                    continue

                key = term.casefold()
                if key in seen:
                    continue
                seen.add(key)
                seeds.append({
                    "term": term,
                    "description": description,
                    "section": section,
                    # Which blocks this term came from, so a build restricted to
                    # part of the project does not seed the whole game.
                    "blocks": [block_idx],
                    "source_ref": f"block {block_idx}, string {string_idx}",
                })

        seeds.extend(self._speaker_seed_entries(seen))
        return seeds

    def _speaker_seed_entries(self, seen: Set[str]) -> List[Dict[str, Any]]:
        """Every NPC that holds a conversation in the loaded message groups.

        The name is the game's own placement name ("Bou", "Kolin"). Left without
        a description on purpose: the describe pass reads that NPC's own lines
        and works out who they are, which is exactly the evidence a translator
        needs to pick the Ukrainian name.
        """
        data = getattr(getattr(self.mw, "data_store", None), "data", None)
        if not isinstance(data, list):
            return []

        lines, blocks = self._lines_by_speaker(data)
        out: List[Dict[str, Any]] = []
        for name, samples in sorted(lines.items()):
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "term": name,
                "blocks": sorted(blocks.get(name, ())),
                # A placement code like "Bou" or "zrA" means nothing on its own.
                # Its lines are the only evidence of who it is, and they cannot be
                # found by searching for the code, so they are carried here: the
                # describe pass turns them into "who this is", and the translate
                # pass proposes the name from that.
                "description": self._speaker_evidence(name, samples),
                "section": "Characters",
                "provisional": True,
                "source_ref": f"{len(samples)} attributed line(s)",
            })
        return out

    _EVIDENCE_LINES = 6
    _EVIDENCE_LINE_CHARS = 160

    def _lines_by_speaker(self, data) -> Tuple[Dict[str, List[str]], Dict[str, Set[int]]]:
        """Group every attributed line under the character who speaks it.

        Also returns which blocks each character speaks in, so a build limited
        to part of the project seeds only the characters that appear there.
        """
        from utils.utils import remove_all_tags

        lines: Dict[str, List[str]] = {}
        blocks: Dict[str, Set[int]] = {}
        for block_idx, block in enumerate(data):
            if not isinstance(block, (list, tuple)):
                continue
            for string_idx, value in enumerate(block):
                try:
                    name = self.get_speaker_for_string(block_idx, string_idx)
                except Exception as exc:
                    log_debug(f"rules.GameRules._lines_by_speaker: ignored {exc!r}")
                    continue
                if not name or name == self._SYSTEM_SPEAKER:
                    continue
                text = " ".join(remove_all_tags(str(value or "")).split())
                if text:
                    lines.setdefault(name, []).append(text)
                    blocks.setdefault(name, set()).add(block_idx)
        return lines, blocks

    def _speaker_evidence(self, name: str, samples: List[str]) -> str:
        """Raw evidence for who a placement code is: their own longest lines.

        Longest first because one-word replies ("Yes.", "Hmm...") identify
        nobody, while a full sentence usually names a role, a place or a
        relationship.
        """
        best = sorted(set(samples), key=len, reverse=True)[: self._EVIDENCE_LINES]
        if not best:
            return ""
        quoted = "; ".join(f'"{s[: self._EVIDENCE_LINE_CHARS]}"' for s in best)
        return (
            f"In-game speaker id {name} ({len(samples)} lines). "
            f"Identify who this is from what they say: {quoted}"
        )

    # An item window is a sentence, hard-wrapped to the window width, with the
    # item's own name coloured inside it ("Power has returned to the\n{red}
    # Dominion Rod{white}!"). Line breaks are therefore layout, not structure --
    # reading the first line as the name yields half a sentence.
    #
    # {color:red} in the editor is {escape:255:000001} in the stored data, so
    # both spellings are matched. 000000 / white is the reset back to body text
    # and never opens a name.
    _COLOR_OPEN_RE = re.compile(
        r"\{color:(?!white\})[^}]*\}|\{escape:255:(?!000000\})\d{6}\}"
    )
    _COLOR_ANY_RE = re.compile(r"\{color:[^}]*\}|\{escape:255:\d{6}\}")

    @classmethod
    def _item_name_in(cls, raw_text: str) -> str:
        """The coloured item name inside an item window, or "" if there is none.

        Fails closed on purpose: a window whose name is not marked up gives
        nothing, and the AI sweep finds that item like any other term. Guessing
        instead fills the glossary with sentence fragments.
        """
        from utils.utils import remove_all_tags

        opener = cls._COLOR_OPEN_RE.search(raw_text or "")
        if opener is None:
            return ""
        rest = raw_text[opener.end():]
        closer = cls._COLOR_ANY_RE.search(rest)
        span = rest[:closer.start()] if closer else rest
        name = " ".join(remove_all_tags(span).split())
        # A coloured run that spans a whole clause is emphasis, not a name. The
        # longest real item names run to about four words ("Bomb Bag and Bombs").
        return name if name and len(name.split()) <= 5 else ""

    def get_preview_window_style(self, block_idx: Optional[int] = None,
                                 string_idx: Optional[int] = None) -> Dict[str, Any]:
        """Visual style of the message window for the game-like preview.

        The window TYPE comes from the message's own INF1 attributes
        (fuki_kind byte, dusklight JMSMesgEntry_c): talk box, wooden/stone
        sign, item-get window (item icon + indented text), cutscene
        subtitles, location plate, Midna / light-spirit talk variants, etc.
        Message ID 0x02A5 forces the Item screen. Shared values from
        dusklight sources:
          - talk frame alpha 0.9 (mBoxTalkAlphaP), text offset +4.5,0
            (mTextPosX/Y), black text shadow at +2,+2 (shadow pane TEV);
          - per-character halo colors per window kind (dMsgScrnLight_c);
          - text brightness: main text modulated by TEV white (200,200,200).
        """
        from .window_kinds import (
            effective_fuki_kind, window_style_for_kind, layout_for_kind,
        )
        fuki_kind = None
        if block_idx is not None and string_idx is not None:
            attrs = self.get_message_attributes(block_idx, string_idx)
            fuki_kind = effective_fuki_kind(attrs)
        # window_layouts.json drives pagination and lets users name/describe
        # window kinds the catalog doesn't know yet
        layout = layout_for_kind(self._get_window_layouts(), fuki_kind)
        mw = getattr(self, 'mw', None)
        if mw is not None and not getattr(mw, "use_per_window_layouts", True):
            layout = dict(layout)
            layout["lines_per_page"] = getattr(self.mw, "lines_per_page", 4)
        return window_style_for_kind(fuki_kind, layout)

    def _get_window_layouts(self):
        cached = getattr(self, "_window_layouts", None)
        if cached is None:
            from .window_kinds import load_window_layouts
            cached = load_window_layouts(os.path.dirname(self._window_layouts_read_path()))
            self._window_layouts = cached
        return cached

    # -- message windows for the preview and the Settings table -------------------

    # Rows of the Settings table: (key, label, fuki kinds the row writes to; None = the default entry).
    WINDOW_LAYOUT_GROUPS = (
        ("dialog", "Dialogue (all talk variants)", None),
        ("signs", "Wood / stone signs", ("2", "6")),
        ("kanban_talk", "Dialogue (kanban)", ("15",)),
        ("item", "Item window", ("9",)),
        ("explain", "Descriptions / save", ("16",)),
        ("subtitles", "Subtitles", ("1", "5")),
        ("titles", "Location / boss name", ("12", "19")),
        ("howling", "Howling", ("17",)),
        ("credits", "Staff credits", ("7",)),
    )

    def get_window_presets(self) -> list:
        from .window_kinds import PREVIEW_WINDOW_PRESETS
        return list(PREVIEW_WINDOW_PRESETS)

    def get_window_preset_label(self, preset, auto_style=None) -> str:
        from .window_kinds import preset_label
        return preset_label(preset, auto_style)

    def get_window_preset_labels(self) -> list:
        from .window_kinds import EXPLAIN_WINDOW_STYLE, PREVIEW_WINDOW_PRESETS, WINDOW_KIND_STYLES, preset_label
        names = [preset_label(preset) for preset in PREVIEW_WINDOW_PRESETS]
        names.extend("Auto: " + style.get("kind_name", "") for style in WINDOW_KIND_STYLES.values())
        names.append("Auto: " + EXPLAIN_WINDOW_STYLE.get("kind_name", "Explain"))
        return [name for name in names if name]

    def get_window_style_for_preset(self, preset) -> Optional[Dict[str, Any]]:
        from .window_kinds import EXPLAIN_PRESET_KEY, layout_for_kind, window_style_for_preset
        kind = None if preset == EXPLAIN_PRESET_KEY else preset
        return window_style_for_preset(preset, layout_for_kind(self._get_window_layouts(), kind))

    def get_window_frame(self, style: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """BLO/BTI geometry and picture of the window from the local retail dump, when present."""
        from .window_frame_loader import frame_to_geometry, load_window_frame, screen_class_for_kind
        screen_class = screen_class_for_kind(style.get("fuki_kind"), style)
        frame = load_window_frame(screen_class, self.mw) if screen_class else None
        if frame is None:
            return None
        return {"geometry": frame_to_geometry(frame), "image": frame.image}

    def get_window_item_icon(self, block_idx, string_idx):
        from .window_frame_loader import load_item_icon
        attrs = self.get_message_attributes(block_idx, string_idx)
        item_no = (attrs or {}).get("item_no") or 0
        if not item_no and attrs:
            # Game: mItemIndex = messageID - 0x65, with 0x02A5 remapped to 0x40.
            message_id = int(attrs.get("message_id") or 0)
            if message_id == 0x02A5:
                item_no = 0x40
            elif 0 < message_id - 0x65 <= 0xFF:
                item_no = message_id - 0x65
        return load_item_icon(item_no, self.mw) if item_no else None

    def get_window_text_offset_y(self, text_box_height, font_height, line_space, max_lines, used_lines) -> float:
        from .window_frame_loader import textbox_height_center
        return textbox_height_center(text_box_height, font_height, line_space, max_lines, used_lines)

    def get_window_layout_groups(self) -> list:
        return list(self.WINDOW_LAYOUT_GROUPS)

    def _window_layouts_user_path(self) -> str:
        """Where Settings writes the limits: never into ``plugins/`` (rule 8)."""
        return self.window_layouts_path or str(user_plugin_dir(os.path.basename(self.data_dir)) / "window_layouts.json")

    def _window_layouts_read_path(self) -> str:
        """The user's copy of the limits if there is one, else the plugin's shipped default."""
        user_path = self._window_layouts_user_path()
        return user_path if os.path.isfile(user_path) else os.path.join(self.data_dir, "window_layouts.json")

    def get_window_layouts_document(self) -> Optional[Dict[str, Any]]:
        try:
            with open(self._window_layouts_read_path(), encoding="utf-8") as stream:
                document = json.load(stream)
        except Exception as error:
            log_debug(f"zelda_bmg: failed to load window_layouts.json: {error}")
            return {"default": {}, "kinds": {}}
        return document if isinstance(document, dict) else {"default": {}, "kinds": {}}

    def save_window_layouts_document(self, document: Dict[str, Any]) -> None:
        atomic_write_text(self._window_layouts_user_path(), json.dumps(document, indent=4, ensure_ascii=False) + "\n")
        self._window_layouts = None

    def get_string_layout(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        """Window-kind layout defaults for one string (widths, font,
        lines-per-page), from window_layouts.json keyed by the message's
        fuki_kind. Used by the app's width checks / autofix / AI wrapping
        unless the string has an explicit override."""
        mw = getattr(self, 'mw', None)
        if mw is not None and not getattr(mw, "use_per_window_layouts", True):
            return None
        attrs = self.get_message_attributes(block_idx, string_idx)
        if attrs is None:
            return None
        from .window_kinds import effective_fuki_kind, layout_for_kind
        fuki_kind = effective_fuki_kind(attrs)
        layout = layout_for_kind(self._get_window_layouts(), fuki_kind)
        layout = self._resolve_auto_widths(layout, fuki_kind)
        return layout or None

    _AUTO_WIDTH_CACHE_VERSION = 1

    def _auto_width_signature(self) -> str:
        """Fingerprint the settings that affect measured string widths."""
        import hashlib
        import json

        payload = {
            "version": self._AUTO_WIDTH_CACHE_VERSION,
            "font_map": getattr(self.mw, 'font_map', None) or {},
            "icon_sequences": getattr(self.mw, 'icon_sequences', []) or [],
            "tag_mappings": getattr(self.mw, 'default_tag_mappings', None) or {},
        }
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode('utf-8')
        return hashlib.sha256(encoded).hexdigest()

    def export_runtime_session_state(self) -> Dict[str, Any]:
        """Return small derived caches that are safe to persist with a session."""
        cached = getattr(self, "_auto_kind_widths_cache", None)
        if not cached:
            return {}
        ds = getattr(self.mw, 'data_store', None) if self.mw else None
        data = getattr(ds, 'data', None) if ds is not None else None
        if not isinstance(data, list) or cached[0] != (id(data), len(data)):
            return {}
        return {
            "version": self._AUTO_WIDTH_CACHE_VERSION,
            "auto_kind_widths": dict(cached[1]),
            "auto_kind_widths_signature": self._auto_width_signature(),
        }

    def restore_runtime_session_state(self, state: Dict[str, Any]) -> None:
        """Restore calibrated widths when their width-affecting settings match."""
        if not isinstance(state, dict) or state.get("version") != self._AUTO_WIDTH_CACHE_VERSION:
            return
        if state.get("auto_kind_widths_signature") != self._auto_width_signature():
            return
        raw_widths = state.get("auto_kind_widths")
        if not isinstance(raw_widths, dict):
            return
        try:
            widths = {int(kind): int(width) for kind, width in raw_widths.items() if int(width) > 0}
        except (TypeError, ValueError):
            return
        ds = getattr(self.mw, 'data_store', None) if self.mw else None
        data = getattr(ds, 'data', None) if ds is not None else None
        if not isinstance(data, list) or not data:
            return
        cache_token = (id(data), len(data))
        self._auto_kind_widths_cache = (cache_token, widths)
        log_info(f"zelda_bmg: restored calibrated window-kind widths from session: {widths}")

    def _resolve_auto_widths(self, layout: Dict[str, Any], fuki_kind) -> Dict[str, Any]:
        """Resolve automatic limits from persisted or freshly measured widths."""
        if not layout:
            return layout
        wants_auto = layout.get("max_width") == "auto" or layout.get("warn_width") == "auto"
        if not wants_auto:
            return layout
        layout = dict(layout)
        auto_max = self._get_auto_kind_widths().get(int(fuki_kind or 0), 0)
        if auto_max > 0:
            if layout.get("max_width") == "auto":
                layout["max_width"] = auto_max
            if layout.get("warn_width") == "auto":
                layout["warn_width"] = max(1, auto_max - 20)
        else:
            for key in ("max_width", "warn_width"):
                if layout.get(key) == "auto":
                    layout.pop(key)
        return layout

    def _get_auto_kind_widths(self) -> Dict[int, int]:
        """Measure widest original line per window kind, once per dataset."""
        ds = getattr(self.mw, 'data_store', None) if self.mw else None
        data = getattr(ds, 'data', None) if ds is not None else None
        if not isinstance(data, list) or not data:
            return {}

        cache_token = (id(data), len(data))
        cached = getattr(self, "_auto_kind_widths_cache", None)
        if cached is not None and cached[0] == cache_token:
            return cached[1]

        from .window_kinds import decode_message_attributes
        from utils.utils import calculate_string_width

        font_map = getattr(self.mw, 'font_map', None) or {}
        icon_sequences = getattr(self.mw, 'icon_sequences', [])
        tag_mappings = getattr(self.mw, 'default_tag_mappings', None)
        result: Dict[int, int] = {}
        try:
            for b_idx, block in enumerate(data):
                if not isinstance(block, list) or not block:
                    continue
                bmg, _, _ = self._get_bmg_for_block(b_idx)
                messages = getattr(bmg, "messages", None) if bmg is not None else None
                if not messages:
                    continue
                for s_idx, text in enumerate(block):
                    if s_idx >= len(messages):
                        break
                    kind = decode_message_attributes(
                        getattr(messages[s_idx], "info", b"")).get("fuki_kind", 0)
                    for line in str(text).split('\n'):
                        if not line:
                            continue
                        width = calculate_string_width(
                            line, font_map, icon_sequences=icon_sequences,
                            default_tag_mappings=tag_mappings)
                        if width > result.get(kind, 0):
                            result[kind] = width
        except Exception as e:
            log_debug(f"zelda_bmg: auto width calibration failed: {e}")

        self._auto_kind_widths_cache = (cache_token, result)
        log_info(f"zelda_bmg: calibrated window-kind widths from originals: {result}")
        return result

    def get_text_representation_for_preview(self, data_string: str) -> str:
        """Get the text representation for preview."""
        newline_symbol = "↵"
        if self.mw and hasattr(self.mw, "newline_display_symbol"):
            val = self.mw.newline_display_symbol
            if isinstance(val, str):
                newline_symbol = val
        aliased = self.replace_tags_with_aliases(str(data_string))
        processed_string = aliased.replace('\n', newline_symbol)
        
        show_dots = False
        if self.mw and hasattr(self.mw, "show_multiple_spaces_as_dots"):
            val = self.mw.show_multiple_spaces_as_dots
            if isinstance(val, bool):
                show_dots = val
        return convert_spaces_to_dots_for_display(processed_string, show_dots)

    def get_text_representation_for_editor(self, data_string_subline: str) -> str:
        """Get the text representation for editor."""
        return super().get_text_representation_for_editor(str(data_string_subline))

    def convert_editor_text_to_data(self, text: str) -> str:
        """Convert editor text to data."""
        return super().convert_editor_text_to_data(str(text))

    def get_default_tag_mappings(self) -> Dict[str, str]:
        """Canonical aliases generated from the authoritative escape catalogue."""
        return self.escape_catalog.static_aliases()
