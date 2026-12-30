"""Re-wrap rules of Majora's Mask 3D text boxes (``BaseGameRules.get_reflow_rules``)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

_DESCRIPTION = "Item description in the pause menu"
_ROLES = frozenset({"Dialogue", "Item get message", _DESCRIPTION, "Bombers' Notebook entry", "Sheikah Stone hint"})
# Box styles that hold running text; records, music, title cards and credits show their lines as typed.
_BOXES = frozenset({0, 1, 32, 33, 96})
# The widest English line of those boxes, by role: the re-wrap lays out to it, the editor accepts more.
_WIDTHS = {_DESCRIPTION: 247, "Bombers' Notebook entry": 274}
_DIALOGUE_WIDTH = 262
# Tags that draw nothing, or something of a known width. Any other tag is a choice, a position or a value the
# game fills in.
_STATIC = re.compile(r"\{(?:color:[\w-]+|delay:\d+|sfx:\w+|event:\w+|quicktext-on|quicktext-off|persistent|"
                     r"flow:[\w-]+|box-break|btn:[\w-]+|text-speed:\w+|background:[\w-]+|name)\}")
_BUTTON = re.compile(r"\{btn:[\w-]+\}")
_WIDEST_NAME = "Лінкольн"     # the longest name the player can type
_BUTTON_ROOM = "ШШ"           # a button icon is about a line high; the font table does not give its width


def _skip_page(page: str) -> Optional[str]:
    if "{choices" in page:
        return "answer choices"
    if re.search(r"\{(?:xpos|center|right|layout|indent)\b", page):
        return "positioned text"
    if "{" in _STATIC.sub("", page):
        return "a value the game fills in"
    return None


def _skip_description(page: str) -> Optional[str]:
    return _skip_page(page.removeprefix("{indent}"))     # the indent of the item's name, which stays its own line


def rules_for(attributes: Optional[Dict[str, Any]], role: str) -> Optional[Dict[str, Any]]:
    """The re-wrap rules of one message; None when its window shows the lines as typed."""
    if role not in _ROLES or not attributes or attributes["textbox_type"] not in _BOXES:
        return None
    description = role == _DESCRIPTION
    return {"page_break": r"\{box-break\}", "grow": True, "warn_width": _WIDTHS.get(role, _DIALOGUE_WIDTH),
            # A pause keeps its break; so does the end of an item's coloured name.
            "hard_break": r"\{delay:\d+\}|\{flow:[\w-]+\}" + (r"|\{color:default\}\s*\n" if description else ""),
            "glue_left": r"\{color:default\}|\{quicktext-off\}", "keep_first_line": role == "Item get message",
            "skip_page": _skip_description if description else _skip_page,
            "measure_as": lambda line: _BUTTON.sub(_BUTTON_ROOM, line.replace("{name}", _WIDEST_NAME))}
