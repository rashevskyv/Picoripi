"""Splatoon Raiders plugin: box widths from the game data and the Ukrainian letters the build adds to a font."""
import io

import pytest

from plugins.splatoon_raiders import build, limits


def test_talk_line_widths_match_the_console():
    # Measured on the console 2026-12-02: the 890 px line fits the 896 px talk window.
    assert limits.line_width("Отже, сьогодні 31-й день після нашої аварійної посадки.") == pytest.approx(889, abs=1)
    assert limits.line_width("Еге. Еге... (Легше сказати, ніж зробити. І досі не розумію,") > 896


def test_tags_draw_nothing_and_page_breaks_start_lines():
    assert limits.line_width("{color:red}Хм.{reset}") == limits.line_width("Хм.")
    assert limits.lines_of("Раз{pageBreak}Два\nТри") == ["Раз", "Два", "Три"]


def test_box_of_talk_pane_and_unknown():
    assert limits.box_of("EventFlowMsg/Anything", "x")["width"] == 896
    pane = limits.box_of("LayoutMsg/CampShip_BackpackEnhanceMenu_00", "L_Btn_00-T_Btn_00")
    assert (pane["font"], pane["em"], pane["width"]) == ("Treasure", 48.0, 300)
    other = limits.box_of("Glossary/BackpackEnhance", "GadgetDmgAddRt")
    assert other["source"] == "widest official text of this box" and other["width"] > 0
    # items of one list share a box; an enemy's name and behaviour texts do not
    blaster = limits.box_of("Glossary/WeaponName", "Blaster_A")["width"]
    assert blaster == limits.box_of("Glossary/WeaponName", "Blaster_F")["width"]
    assert limits.box_class("CommonMsg/Collection/CollectionEnemy", "SakeLeg_Name_00") != \
        limits.box_class("CommonMsg/Collection/CollectionEnemy", "SakeLeg_Behavior_00")


def _font_with(letters: str) -> bytes:
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen

    names = [".notdef"] + [f"g{i}" for i in range(len(letters))]
    strings = {}
    for name in names:
        pen = T2CharStringPen(500, None)
        pen.moveTo((50, 0)); pen.lineTo((450, 0)); pen.lineTo((450, 700)); pen.lineTo((50, 700)); pen.closePath()
        strings[name] = pen.getCharString()
    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({ord(ch): f"g{i}" for i, ch in enumerate(letters)})
    fb.setupCFF("Test", {"FullName": "Test"}, strings, {})
    fb.setupHorizontalMetrics({name: (500, 50) for name in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "Test", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    out = io.BytesIO()
    fb.save(out)
    return out.getvalue()


def test_ukrainian_letters_are_added_once():
    from fontTools.ttLib import TTFont

    otf = build.add_ukrainian_letters(_font_with("IiÏïЭэГг"))
    cmap = TTFont(io.BytesIO(otf)).getBestCmap()
    assert all(cp in cmap for cp in (0x406, 0x456, 0x407, 0x457, 0x404, 0x454, 0x490, 0x491))
    assert cmap[0x406] == cmap[ord("I")] and cmap[0x404] != cmap[ord("Э")]
    assert build.add_ukrainian_letters(otf) is None             # already there
    assert build.add_ukrainian_letters(_font_with("Ii")) is None  # no Cyrillic to make them from
