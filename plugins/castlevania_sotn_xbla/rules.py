"""Castlevania: Symphony of the Night (XBLA / NocturneRecomp): the MEDIA/strings_<code>.bin menu strings as text units.

``strings_bin.py unpack`` writes ``source/strings_<code>.json`` (one block per file, see that module); the translated
``translation/strings_en.json`` is built into ``mods/uk/game/MEDIA/strings_uk.bin``, which NocturneRecomp loads for its
Ukrainian language slot (``user_language = 13``). Fonts and scales ride along in the document and are written back as is.
``ps1_text.py unpack`` writes ``source/ps1text.json`` (the PS1-side text: menu words, items, relics, spells, bestiary,
cutscene scripts); its translation is built into ``mods/uk/game/MEDIA/ps1text_uk.bin`` plus ``ps1font_uk.bin`` with the
Ukrainian 8x8 cells. Both documents share the {format, blocks: [{name, lines, ...}]} shape and this rules class.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from plugins.base_game_rules import BaseGameRules
from plugins.castlevania_sotn_xbla import ps1_text, strings_bin


def is_document(value: Any) -> bool:
    return strings_bin.is_document(value) or ps1_text.is_document(value)


class GameRules(BaseGameRules):
    """XBLA strings_<code>.bin text units (see the module docstring)."""

    def __init__(self, main_window_ref=None):
        super().__init__(main_window_ref)
        self._last_doc: Optional[dict] = None
        self._save_doc: Optional[dict] = None

    def get_display_name(self) -> str:
        return "Castlevania: Symphony of the Night (XBLA)"

    def get_file_formats(self) -> list:
        from core.formats import DEFAULT_FORMATS, FileFormat
        return [FileFormat((".json",), "json", "SotN XBLA text"), *DEFAULT_FORMATS[1:]]

    def get_enter_char(self) -> str:
        return "\n"

    def get_shift_enter_char(self) -> str:
        return "\n"

    def load_data_from_json_obj(self, json_obj: Any) -> Tuple[List[List[str]], Dict[str, str]]:
        if not is_document(json_obj):
            return super().load_data_from_json_obj(json_obj)
        self._last_doc = json_obj
        blocks = [[str(line) for line in block.get("lines", [])] for block in json_obj["blocks"]]
        names = {str(i): str(block.get("name", i)) for i, block in enumerate(json_obj["blocks"])}
        return blocks or [[]], names

    def prepare_save_context(self, context) -> None:
        """The document is written from its source version (fonts, scales, block order)."""
        self._save_doc = None
        for version in reversed(list(context.existing_versions())):
            try:
                doc = json.loads(bytes(version).decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                continue
            if is_document(doc):
                self._save_doc = doc
                return

    def save_data_to_json_obj(self, data: list, block_names: dict) -> Any:
        doc = self._save_doc if self._save_doc is not None else self._last_doc
        if doc is None or not data or not all(isinstance(block, list) for block in data):
            return super().save_data_to_json_obj(data, block_names)
        out = {key: value for key, value in doc.items() if key != "blocks"}
        out["blocks"] = []
        for index, block in enumerate(doc["blocks"]):
            new_block = dict(block)
            lines = list(block.get("lines", []))
            if index < len(data):
                new = [str(line) for line in data[index]]
                lines = new + lines[len(new):]
            new_block["lines"] = lines
            out["blocks"].append(new_block)
        return out

    def reset_runtime_state(self) -> None:
        self._last_doc = self._save_doc = None
