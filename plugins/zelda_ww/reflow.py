"""Re-wrap rules of Wind Waker HD dialogue windows (``BaseGameRules.get_reflow_rules``)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

# Balloons the game fills with running text; signs, tablets and status screens show their lines as typed.
_BALLOONS = frozenset({"Text", "Text-Centered", "Subtitle", "GettingItems", "NoBorder-BlackLetters",
                       "NoBorder-WhiteLetters"})
# Speakers whose text is a card, a letter or a menu, not speech.
_TYPED_AS_SHOWN = frozenset({"Letter", "Poster", "Options", "Figurine", "FigurineExplanation", "Sign", "CabanaSign",
                             "Ganon-sTowerSign", "StoneTablet", "ZephosTablet", "CyclosTablet", "MapScreen",
                             "Narration"})
# Tags that draw nothing of unknown width; any other tag may be a number or a name the game fills in.
_STATIC = re.compile(r"\[(?:/C|Red|White|Cyan|Green|Blue|Purple|Yellow|Wait:\d+|InstanceDisp\w+|SE:\d+|Close:\d+|"
                     r"Return:\d+|CreditPositon|Camera:[\w:]+|Action:\w+|Size:\d+|R|Y|X|A|B|ZR|ZL|LS|RS|LS-\w+|"
                     r"[UDLR]-Arrow|Arrows|Plus|A-Burst|TargetIcon|MusicalNote|HeartIcon|Name)\]")
_CHOICE = re.compile(r"\[(?:\d+Choices|Choice)", re.I)
# The longest player name the game lets the player type.
_WIDEST_NAME = "Лінкольн"


def _skip_page(page: str) -> Optional[str]:
    if _CHOICE.search(page):
        return "answer choices"
    if any(int(size) > 100 for size in re.findall(r"\[Size:(\d+)\]", page)):
        return "enlarged text"
    if "[" in _STATIC.sub("", page):
        return "a value the game fills in"
    return None


def rules_for(attributes: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The re-wrap rules of one HD message; None when its window shows the lines as typed."""
    if not attributes or attributes["balloon"] not in _BALLOONS or attributes["character"] in _TYPED_AS_SHOWN:
        return None
    return {"skip_page": _skip_page, "grow": True, "hard_break": r"\[Wait:\d+\]", "glue_left": r"\[/C\]",
            "keep_first_line": attributes["balloon"] == "GettingItems",
            "measure_as": lambda line: line.replace("[Name]", _WIDEST_NAME)}
