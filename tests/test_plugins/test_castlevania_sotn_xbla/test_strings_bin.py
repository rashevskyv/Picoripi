"""Castlevania: Symphony of the Night (XBLA): the strings_<code>.bin codec and the plugin's document save.

The unit tests use a synthetic table; the real-data test round-trips every shipped strings file and skips when the
stock files (``source/MEDIA`` in the owner workspace, see ``tests/romhacking_root.py``) are missing.
"""
import pytest

import romhacking_root
from plugins.castlevania_sotn_xbla import strings_bin
from plugins.castlevania_sotn_xbla.rules import GameRules

MEDIA = romhacking_root.under(r"Castlevania\Symphony of the Night\Xbox 360\source\MEDIA")
ENTRIES = [
    {"text": "START GAME", "font": "Arial\0", "scale": 750},
    {"text": "", "font": "\0", "scale": 0},  # an empty text and a lone 00 put the next text at an odd offset
    {"text": "Ґанок\nрядок 2", "font": "null", "scale": 1000},  # unterminated, as the shipped files have it
]


def test_build_matches_the_documented_layout():
    data = strings_bin.build(ENTRIES[:1])
    assert data[:4] == b"\0\0\0\x01"
    assert data[4:16] == (16).to_bytes(4, "big") + (16 + 22).to_bytes(4, "big") + (750).to_bytes(4, "big")
    assert data[16:] == "START GAME".encode("utf-16-be") + b"\0\0" + b"Arial\0"


def test_parse_inverts_build_with_odd_offsets_and_cyrillic():
    assert strings_bin.parse(strings_bin.build(ENTRIES)) == ENTRIES


def test_document_save_keeps_fonts_scales_and_the_block_name():
    rules = GameRules()
    doc = strings_bin.to_document("strings_en.bin", ENTRIES)
    data, names = rules.load_data_from_json_obj(doc)
    assert data == [["START GAME", "", "Ґанок\nрядок 2"]]
    assert names == {"0": "strings_en.bin"}
    saved = rules.save_data_to_json_obj([["ПОЧАТИ ГРУ", "", "Ґанок\nрядок 2"]], names)
    assert saved["format"] == strings_bin.FORMAT
    assert saved["blocks"][0]["name"] == "strings_en.bin"
    assert saved["blocks"][0]["fonts"] == ["Arial\0", "\0", "null"]
    assert saved["blocks"][0]["scales"] == [750, 0, 1000]
    assert strings_bin.from_document(saved)[0]["text"] == "ПОЧАТИ ГРУ"


def test_shipped_strings_files_round_trip_byte_for_byte():
    files = sorted(MEDIA.glob("strings_*.bin")) if MEDIA.is_dir() else []
    if not files:
        pytest.skip(f"no XBLA MEDIA files at {MEDIA}")
    for path in files:
        data = path.read_bytes()
        entries = strings_bin.parse(data)
        assert len(entries) == 355, path.name
        assert strings_bin.build(entries) == data, path.name
