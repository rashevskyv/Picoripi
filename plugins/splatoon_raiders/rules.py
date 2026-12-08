"""Splatoon Raiders (Nintendo Switch 2) plugin: MSBT texts in the zstd SARC archives of romfs/Mals.

The game (title 0400380020056000, version 1.1.0) runs on the Tears of the Kingdom engine family: ``Mals/<lang>.
Product.110.sarc.zs`` (zstd without a dictionary), UTF-8 MSBT files with TotK's tag groups, scrambled OpenType
fonts in ``Font/Font.Nin_Ounce_NVN2.bfarc.zs``. So the TotK rules are reused (``plugins.zelda_totk``); TotK's
speaker table and cutscene width do not apply and are switched off here.

The source is the unencrypted ``.nup`` package (``plugins.zelda_oot_switch2.nup``; no keys): the wizard copies out
the text, the font archive and the resource size tables into ``romfs/``. The English slot (``USen``) is the
project's source. Widths: every message is measured in the font and glyph size of the box it is shown in, against
that box's width (``limits.py``). The build (``build.py``) writes a mods folder for NX2 loaders.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from core.i18n import tr
from plugins.common.disc_source import write_source_mark
from plugins.zelda_oot_switch2 import nup
from plugins.zelda_totk.preview import BoxFacts
from plugins.zelda_totk.rules import GameRules as TotkRules
from utils.atomic_io import atomic_write_bytes

from . import build, limits
from .config import (MODS_TARGET, PLUGIN_PREFIX, PROBLEM_DEFINITIONS, REFERENCE_LANGUAGES, SOURCE_SUBFOLDER,
                     TEXT_ARCHIVE, TITLE_ID, UNPACKED_PREFIXES)

# The NPC talk window (limits.TALK). The source font has no І Ї Є Ґ: the preview shows the game's own font.
TALK_BOX = BoxFacts(fonts=("../Font/Font.Nin_Ounce_NVN2.bfarc.zs",),
                    names=("SpMainRepairGlyph", "SpMain", "FOT-KurokaneStd-EB"),
                    em=limits.TALK["em"], width=float(limits.TALK["width"]), lines=3)


class GameRules(TotkRules):
    """Splatoon Raiders (Switch 2)."""

    problem_prefix = PLUGIN_PREFIX
    reference_languages = REFERENCE_LANGUAGES
    problem_definitions = PROBLEM_DEFINITIONS
    preview_box = TALK_BOX

    def get_display_name(self) -> str:
        return "Splatoon Raiders (Switch 2)"

    def includes_source_file(self, rel_path: str) -> bool:
        return rel_path.replace("\\", "/").rsplit("/", 1)[-1] == TEXT_ARCHIVE

    # -- wizard ------------------------------------------------------------------

    def identify_source(self, path: str) -> Optional[Dict[str, str]]:
        try:
            with open(path, "rb") as stream:
                head = stream.read(nup.TITLES + nup.TITLE_SIZE)
        except OSError:
            return None
        if not nup.is_nup(head) or nup.title_of(head)[0] != TITLE_ID:
            return None
        return {"role": "base", "platform": "switch2"}

    def unpack_sources(self, sources: Dict[str, str], target_dir: str,
                       progress: Callable[[int, str], None], is_cancelled: Callable[[], bool]) -> Optional[str]:
        """Copy the text, the font archive and the size tables out of the ``.nup`` into ``target_dir``."""
        path = sources.get("base")
        if not path:
            return None
        with open(path, "rb") as stream:
            package = nup.Nup(stream)
            if package.title_id != TITLE_ID:
                raise ValueError(tr("This package is title {0}, not Splatoon Raiders ({1}).", package.title_id, TITLE_ID))
            wanted = [entry for entry in package.entries if entry.path.startswith(UNPACKED_PREFIXES)]
            for done, entry in enumerate(wanted):
                if is_cancelled():
                    return None
                progress(done * 100 // len(wanted), entry.path)
                atomic_write_bytes(Path(target_dir, *entry.path.split("/")), package.read(entry))
        write_source_mark(target_dir, path)
        progress(100, "")
        return target_dir

    def get_source_subfolder(self) -> Optional[str]:
        return SOURCE_SUBFOLDER

    def default_reference_path(self) -> Optional[str]:
        """The project's own ``romfs/Mals``: it holds every language, so the reference columns need no setting."""
        try:
            return str(self.mw.project_manager.project.metadata.get("source_path") or "") or None
        except AttributeError:
            return None

    # -- widths ------------------------------------------------------------------

    def _box(self, block_idx: Optional[int], string_idx: Optional[int]) -> Optional[Dict[str, Any]]:
        if block_idx is None or string_idx is None:
            return None
        member, msbt = self._member(block_idx)
        if not member or msbt is None or string_idx not in msbt.labels:
            return None
        return limits.box_of(member[:-len(".msbt")] if member.endswith(".msbt") else member, msbt.labels[string_idx])

    def get_string_layout(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        """The box of the message (``limits.box_of``): its width is the target, the hard limit is the same or, for a
        pane whose official text is already wider (the layout shrinks it), that text's width."""
        box = self._box(block_idx, string_idx)
        if box is None:
            return None
        return {"warn_width": box["width"], "max_width": box["max_width"], "font_size": box["em"],
                "font_name": box["font"], "box_source": box["source"]}

    def calculate_string_width_override(self, text: str, font_map: dict, default_char_width: int = 8) -> Optional[int]:
        """The line in the font and glyph size of its message's box (the talk window's when the string is unknown).
        A page break inside the line starts a new line in the game: the widest part counts."""
        analyzer = getattr(self, "problem_analyzer", None) or self
        box = self._box(getattr(analyzer, "_current_scan_block_idx", None), getattr(analyzer, "_current_scan_string_idx", None))
        font, em = (str(box["font"]), float(box["em"])) if box else (limits.DEFAULT_FONT, limits.DEFAULT_EM)
        return round(max(limits.line_width(part, font, em) for part in limits.lines_of(text)))

    # -- build -------------------------------------------------------------------

    def get_build_targets(self) -> List[Dict[str, Any]]:
        return [{"id": MODS_TARGET, "label": tr("Mods folder for NX2 loaders (N-Launcher, nx2-flow, nx2-relink)"),
                 "platforms": ["switch2"], "kind": "files"}]

    def build_target(self, target_id: str, source_dir: str, translation_dir: str, output_dir: str,
                     progress, is_cancelled) -> str:
        if target_id != MODS_TARGET:
            return super().build_target(target_id, source_dir, translation_dir, output_dir, progress, is_cancelled)
        return build.build_mods(source_dir, translation_dir, output_dir, progress, is_cancelled)

    # -- TotK features that need TotK's own data -----------------------------------

    def get_scene_context_for_string(self, block_idx: int, string_idx: int) -> Dict[str, Any]:
        """The MSBT the line comes from, its label and the box it is shown in."""
        resource, msbt = self._member(block_idx)
        result: Dict[str, Any] = {"resource": resource} if resource else {}
        if msbt is not None and string_idx in msbt.labels:
            result["label"] = msbt.labels[string_idx]
        box = self._box(block_idx, string_idx)
        if box is not None:
            result["box"] = f"{box['source']}: {box['width']} px, {box['font']} {box['em']} px"
        return result

    def get_speaker_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        return None

    def get_capabilities(self) -> Set[str]:
        return set()

    def get_external_reference_url(self, term: str) -> Optional[str]:
        return None

    def get_dynamic_name_tags(self) -> dict:
        return {}
