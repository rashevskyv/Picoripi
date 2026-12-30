"""Re-wrap rules of Ocarina of Time 3D text boxes (``BaseGameRules.get_reflow_rules``)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

_DESCRIPTION = "Item description in the pause menu"
_ROLES = frozenset({"Dialogue", "Item get message", "Navi's hint about the place", "System or door message",
                    "Gossip Stone hint", "Navi's note about an enemy", _DESCRIPTION})
# Box styles that hold running text; signs, songs, titles and credits show their lines as typed.
_BOXES = frozenset({0, 2, 4})
_DIALOGUE_WIDTH = 278       # 99% of the English lines of these boxes are no wider; the editor accepts 285
# Tags that draw nothing, or something of a known width. Any other tag is a choice, a position, an item icon or
# a value the game fills in.
_STATIC = re.compile(r"\{(?:color:[\w-]+|center|unskippable|quicktext-on|quicktext-off|box-break(?:-delayed:\w+)?|"
                     r"event|persistent:\w+|sfx:\w+|text-speed:\w+|fade:\w+|textid:\w+|ocarina|name|button:\w+)\}")
_BUTTON = re.compile(r"\{button:\w+\}")
_WIDEST_NAME = "Лінкольн"     # the longest name the player can type
_BUTTON_ROOM = "Ш."           # a button icon: the English lines leave it at most 22 px; the font does not say


def _skip_page(page: str) -> Optional[str]:
    if "-choice}" in page:
        return "answer choices"
    if "{item-icon" in page:
        return "an item icon"
    if "{xpos" in page:
        return "positioned text"
    if "{" in _STATIC.sub("", page):
        return "a value the game fills in"
    return None


def rules_for(attributes: Optional[Dict[str, Any]], role: str) -> Optional[Dict[str, Any]]:
    """The re-wrap rules of one message; None when its window shows the lines as typed."""
    if role not in _ROLES or not attributes or attributes["textbox_type"] not in _BOXES:
        return None
    rules = {"page_break": r"\{box-break(?:-delayed:\w+)?\}", "line_prefix": r"\{center\}", "grow": True,
             "warn_width": _DIALOGUE_WIDTH, "glue_left": r"\{color:default\}|\{quicktext-off\}",
             "keep_first_line": role == "Item get message", "skip_page": _skip_page,
             "measure_as": lambda line: _BUTTON.sub(_BUTTON_ROOM, line.replace("{name}", _WIDEST_NAME))}
    if role == _DESCRIPTION:
        rules["hard_break"] = r"\{color:default\}\s*\n"      # the item's name stays its own line
    return rules
