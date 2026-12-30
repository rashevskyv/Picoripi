r"""Splatoon Raiders text widths: the font, glyph size and width of the box each message is shown in.

Everything comes from the game (version 1.1.0, ``limits.json`` is written by ``python -m
plugins.splatoon_raiders.limits <romfs folder>``, which needs ``Mals/``, ``Layout/`` and
``Font/Font.Nin_Ounce_NVN2.bfarc.zs``):

- Fonts. A layout names a font setting (``Font/...bfarc.zs`` member ``fcpx/<name>.bfcpx``): its glyph size (f32 at
  ``0x1C``: SpMain_S 60, SpMain_L 100) and its OpenType fonts in fallback order. ``SpMain*`` is SpMainRepairGlyph,
  SpMain, FOT-KurokaneStd-EB (at 0.8); ``SpTreasure*`` and ``SpDamageTreasure*`` are NinDev-Treasure_00,
  MotoyaGochikaStd-W8. ``fonts`` holds each chain's advance of every letter the text can use, in 1/1000 em, with
  the Ukrainian letters the build adds (``build.UA_LETTERS``: І Ї from I Ï, Є from a mirrored Э, Ґ from Г).
- Layout messages. ``LayoutMsg/<name>.msbt`` belongs to ``Layout/<name>.Nin_Ounce_NVN2.blarc.zs``; a label names
  the text pane that shows it (``T_GetItem_000`` is pane ``T_GetItem_00``, variant 0; ``L_Part_00-T_Max_00`` is pane
  ``T_Max_00`` of a part layout). The pane's width is the box; its font size times the setting's glyph size is
  the glyph size (``T_Talk_00`` of ``Cmn_TalkWindowNPC_00``: 0.6 x 60 = 36 px, 896 px wide).
- Talk. ``CommonMsg/Talk`` and ``EventFlowMsg`` show in the NPC talk window (``Cmn_TalkWindowNPC_00``, pane
  ``T_Talk_00``). Checked on the console 2026-12-02: lines measured 890 and 906 px fit the window, 951 and 957 px
  run over the speaker's portrait; the measured widths match the screenshots within 1 %. The target is the pane
  (896 px), the hard limit the widest official talk line (937 px; 3-6 lines per language are over 896).
- Everything else. The box is not known, so the limit is the widest line any official Latin-script language
  (US/EU English, French, Spanish, German, Italian, Dutch) gives any label of the same box (``box_class``) in SpMain
  at 36 px: the game shows each of them there. One label's own official width is far stricter than its box.

A pane whose official text is up to 10 % wider than the pane (the layout shrinks such text) gets the wider of the
two as its hard limit and the pane width as the target. Official text much wider than the pane means the pane is
not the box (a part resized by the layout that holds it): the widest official text is the box then.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

LIMITS_FILE = Path(__file__).with_name("limits.json")
TALK_MEMBERS = ("CommonMsg/Talk/", "EventFlowMsg/")
TALK = {"font": "SpMain", "em": 36.0, "width": 896, "source": "Layout/Cmn_TalkWindowNPC_00 T_Talk_00"}
# The widest official talk line (USen Talk_CampShip Collection_Section1, 937 px) is the hard limit; 951 px overflows.
TALK_MAX = 937
PANE_TRUST = 1.1   # official text up to 10 % wider than its pane: the layout shrinks it, the pane is the box
DEFAULT_FONT, DEFAULT_EM = "SpMain", 36.0
OFFICIAL = ("USen", "EUen", "USfr", "EUfr", "USes", "EUes", "EUde", "EUit", "EUnl")
CHAINS = {"SpMain": (("SpMainRepairGlyph", 1.0), ("SpMain", 1.0), ("FOT-KurokaneStd-EB", 0.8)),
          "Treasure": (("NinDev-Treasure_00", 1.0), ("MotoyaGochikaStd-W8", 1.0))}
UA_ALIAS = {"І": "I", "і": "i", "Ї": "Ï", "ї": "ï", "Є": "Э", "є": "э", "Ґ": "Г", "ґ": "г"}
_TAG = re.compile(r"\{[^{}]*\}")
PAGE_BREAK = "{pageBreak}"


def chain_of(setting: str) -> str:
    """The font chain of a font setting name (``SpMain_S.fcpx`` -> ``SpMain``)."""
    return "Treasure" if "Treasure" in setting else "SpMain"


def plain(text: str) -> str:
    """Editor text without its tags (a tag draws nothing that the width counts)."""
    return _TAG.sub("", text)


def lines_of(text: str) -> List[str]:
    """The lines of a message as the window shows them: a page break also starts a new line."""
    return text.replace(PAGE_BREAK, "\n").split("\n")


@lru_cache(maxsize=1)
def table() -> dict:
    try:
        return json.loads(LIMITS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fonts": {}, "panes": {}, "official": {}}


def line_width(text: str, font: str = DEFAULT_FONT, em: float = DEFAULT_EM) -> float:
    """One line's width in pixels; a letter no font has counts as one em."""
    advances = table()["fonts"].get(font, {})
    return sum(advances.get(ch, 1000) for ch in plain(text)) * em / 1000.0


_KINDS = ("Name", "Behavior", "Defeat", "Habitat", "main", "sub", "TwoLine")


def box_class(member: str, label: str) -> Tuple[str, str]:
    """The labels that share one box: a member's list of items, split by the kind a label names."""
    if member.startswith("LogicMsg/"):  # one radio/hint window; the labels are UUIDs
        return "LogicMsg", ""
    if member.startswith("LayoutMsg/"):  # a label names a pane
        return member, re.sub(r"\d+", "#", label)
    tokens = label.split("_")
    kind = "Btn" if tokens[0].startswith("Btn") else "_".join(t for t in tokens if t in _KINDS)
    return member, kind


@lru_cache(maxsize=1)
def _class_widths() -> Dict[Tuple[str, str], int]:
    widest: Dict[Tuple[str, str], int] = {}
    for member, labels in table()["official"].items():
        for label, width in labels.items():
            key = box_class(member, label)
            widest[key] = max(widest.get(key, 0), width)
    return widest


def box_of(member: str, label: str) -> Dict[str, object]:
    """``{"font", "em", "width", "max_width", "source"}`` of the box a message is shown in."""
    data = table()
    pane = data["panes"].get(member, {}).get(label)
    official = data["official"].get(member, {}).get(label, 0)
    if pane:
        font, em, width, source = pane
        widest = round(official * em / 1000.0)
        if widest <= width * PANE_TRUST:
            return {"font": font, "em": em, "width": width, "max_width": max(width, widest), "source": source}
        # The official text is much wider than the pane: a part resized by its parent, or the wrong pane.
        return {"font": font, "em": em, "width": widest, "max_width": widest,
                "source": f"widest official text of this label ({source} is {width} px, not the box)"}
    if member.startswith(TALK_MEMBERS):
        return {**TALK, "max_width": TALK_MAX}
    width = round(_class_widths().get(box_class(member, label), 0) * DEFAULT_EM / 1000.0)
    return {"font": DEFAULT_FONT, "em": DEFAULT_EM, "width": width, "max_width": width,
            "source": "widest official text of this box"}


# -- generator (python -m plugins.splatoon_raiders.limits <romfs>) ----------------------------------------------

def _archive(path: Path) -> Dict[str, bytes]:
    from core.containers.sarc import Sarc, decompress
    return Sarc(decompress(path.read_bytes())[0]).files


def _messages(romfs: Path, language: str) -> Dict[str, Dict[str, str]]:
    from plugins.common.msbt import Msbt
    from plugins.zelda_totk.tags import to_editor
    found: Dict[str, Dict[str, str]] = {}
    for member, raw in _archive(romfs / "Mals" / f"{language}.Product.110.sarc.zs").items():
        if member.endswith(".msbt"):
            msbt = Msbt(raw)
            found[member[:-5]] = {label: to_editor(msbt.messages[i], msbt.little) for i, label in msbt.labels.items()}
    return found


def _advances(fonts: Dict[str, bytes], letters: Iterable[str]) -> Dict[str, Dict[str, int]]:
    from core.font_formats import bfotf
    result: Dict[str, Dict[str, int]] = {}
    for chain, members in CHAINS.items():
        faces = []
        for name, scale in members:
            table_ = bfotf.OpenType(bfotf.decrypt(fonts[f"scft/{name}.bfotf"])[0])
            faces.append((table_, table_.cmap(), scale))
        advances: Dict[str, int] = {}
        for ch in sorted(set(letters)):
            for face, cmap, scale in faces:
                glyph = cmap.get(ord(ch), cmap.get(ord(UA_ALIAS.get(ch, ch))))
                if glyph is not None:
                    advances[ch] = round(face.advance(glyph) * scale * 1000 / face.units_per_em)
                    break
        result[chain] = advances
    return result


def _settings(fonts: Dict[str, bytes]) -> Dict[str, float]:
    """Glyph size of every font setting, by its layout name (``SpMain_S.fcpx``)."""
    return {Path(name).stem + ".fcpx": struct.unpack_from("<f", raw, 0x1C)[0]
            for name, raw in fonts.items() if name.endswith(".bfcpx")}


def _panes(romfs: Path, sizes: Dict[str, float]):
    """``{layout name: {pane name: (font, em, width)}}`` of every text pane of every layout archive."""
    from plugins.manual_3ds import console_render as cr
    result: Dict[str, Dict[str, Tuple[str, float, int]]] = {}
    for path in sorted((romfs / "Layout").glob("*.blarc.zs")):
        panes: Dict[str, Tuple[str, float, int]] = {}
        for name, raw in _archive(path).items():
            if not name.endswith(".bflyt"):
                continue
            layout = cr.parse(raw)
            for pane in layout.panes:
                if pane.kind != "txt1" or pane.font_index >= len(layout.fonts):
                    continue
                setting = layout.fonts[pane.font_index]
                em = round(pane.font_size[0] * sizes.get(setting, 60.0), 2)
                panes[pane.name] = (chain_of(setting), em, round(pane.w))
        result[path.name.split(".")[0]] = panes
    return result


def _pane_for(label: str, own: Dict[str, Tuple[str, float, int]], every: Dict[str, List[Tuple[str, float, int, str]]]):
    """The pane a label names: the longest pane name the label's last part starts with, in its own layout first."""
    name = label.split("-")[-1]
    for pool in (own, None):
        names = own.keys() if pool is not None else every.keys()
        best = max((n for n in names if name.startswith(n)), key=len, default=None)
        if best is None:
            continue
        if pool is not None:
            return own[best], best
        # another layout's pane (a part): the narrowest of the panes of that name
        font, em, width, where = min(every[best], key=lambda item: item[2])
        return (font, em, width), f"{best} of {where}"
    return None, None


def generate(romfs: Path) -> dict:
    fonts = _archive(romfs / "Font" / "Font.Nin_Ounce_NVN2.bfarc.zs")
    texts = {language: _messages(romfs, language) for language in OFFICIAL}
    letters = {ch for language in texts.values() for member in language.values() for text in member.values()
               for ch in plain(text) if ch != "\n"}
    letters |= {chr(c) for c in range(0x20, 0x7F)} | {chr(c) for c in range(0x400, 0x460)} | set("ҐґʼЁё«»—–…’")
    advances = _advances(fonts, letters)
    layouts = _panes(romfs, _settings(fonts))
    every: Dict[str, List[Tuple[str, float, int, str]]] = {}
    for layout, panes in layouts.items():
        for name, (font, em, width) in panes.items():
            every.setdefault(name, []).append((font, em, width, layout))
    panes_out: Dict[str, Dict[str, list]] = {}
    official: Dict[str, Dict[str, int]] = {}
    for member, labels in texts["USen"].items():
        layout = member.split("/", 1)[1] if member.startswith("LayoutMsg/") else None
        for label in labels:
            font = DEFAULT_FONT
            if layout is not None:
                facts, pane = _pane_for(label, layouts.get(layout, {}), every)
                if facts is not None:
                    font = facts[0]
                    where = pane if " of " in pane else f"{pane} of {layout}"
                    panes_out.setdefault(member, {})[label] = [facts[0], facts[1], facts[2], f"Layout/{where}"]
            widest = 0
            for language in texts.values():
                for line in lines_of(language.get(member, {}).get(label, "")):
                    widest = max(widest, sum(advances[font].get(ch, 1000) for ch in plain(line)))
            official.setdefault(member, {})[label] = widest
    return {"fonts": advances, "panes": panes_out, "official": official}


def main(argv: List[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m plugins.splatoon_raiders.limits <romfs folder>")
        return 2
    data = generate(Path(argv[0]))
    LIMITS_FILE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"{LIMITS_FILE}: {sum(map(len, data['panes'].values()))} layout labels with a pane, "
          f"{sum(map(len, data['official'].values()))} labels")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
