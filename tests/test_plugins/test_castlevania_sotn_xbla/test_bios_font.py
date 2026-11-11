"""Castlevania: Symphony of the Night (XBLA): the 12-column BIOS font glyphs and their committed asset."""
import pytest

import romhacking_root
from plugins.castlevania_sotn_xbla import bios_font as F

IMAGE = romhacking_root.under(r"Castlevania\Symphony of the Night\Xbox 360\source\xex_image.bin")


def test_narrow_thins_short_runs_and_keeps_the_ends_of_long_ones():
    assert F.narrow(0b0100_0000_0000_0000) == 0b1000_0000_0000      # column 1 -> 0
    assert F.narrow(0b0110_0000_0000_0000) == 0b0100_0000_0000      # a two-pixel stroke -> one pixel at its centre
    assert F.narrow(0b0000_0000_0000_0011) == 0b0000_0000_0010      # columns 14-15 -> 10 (centre * 3/4)
    assert F.narrow(0b0001_1111_1111_1000) == 0b0011_1111_1100      # columns 3..12 -> 2..9
    assert F.narrow(0b1001_0010_0100_1001) == 0b1010_1010_0101      # separate single strokes stay separate
    assert F.narrow(0) == 0


def test_widen_is_what_the_port_shows():
    for row12 in range(0, 0x1000, 7):
        stored = F.widen(row12)
        assert F.shown(stored) == row12
        for g in range(4):  # the middle column of every triple is doubled
            assert (stored >> (14 - 4 * g)) & 1 == (stored >> (13 - 4 * g)) & 1


def test_shown_rows_merge_rows_3_and_4_of_each_eight_in_modes_1_and_2():
    rows = list(range(1, 16))
    assert F.shown_rows(rows, False) == rows
    merged = F.shown_rows(rows, True)
    assert len(merged) == 13 and merged[3] == 4 | 5 and merged[10] == 12 | 13 and merged[:3] == [1, 2, 3]


def test_asset_holds_the_cyrillic_table_and_the_private_cells_at_12_columns():
    data = F.asset()
    assert len(data) == F.CYRILLIC_BYTES + 36 * len(F.PRIVATE) == 66 * 30 + 8 * 36
    glyphs = F.asset_glyphs(data)
    assert [name for name, _ in glyphs] == list(F.CYRILLIC_NAMES) + list(F.PRIVATE)
    for _, rows in glyphs:
        assert all(F.widen(F.shown(r)) == r for r in rows)  # a stored row shows a 12-column design exactly
    assert any(glyphs[0][1]) and F.CYRILLIC_GLYPHS + F.CYRILLIC_BYTES == 0x82E09A20
    by_name = dict(glyphs)
    for ch, art in F.DESIGN.items():  # every Ukrainian letter is its 12 x 15 design, a private cell under a 3-row pad
        assert len(art) == 15 and all(len(r) == 12 and set(r) <= {"#", "."} for r in art), ch
        assert [F.shown(r) for r in by_name[ch]] == [0] * (3 * (ch in F.PRIVATE)) + F.bits(art), ch
        cols = [x for r in art for x, c in enumerate(r) if c == "#"]
        assert min(cols) % 2 == 0, ch  # the description routine cuts the left part in steps of two columns
    assert set(F.DESIGN) == set(F.PRIVATE) | set(F.CYRILLIC_NAMES) - set("ЁЪЫЭёъыэ")


def test_asset_matches_the_real_image():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    image = IMAGE.read_bytes()
    assert F.glyph_address(image, 0x8440) == F.CYRILLIC_GLYPHS and F.glyph_address(image, 0x8268) == 0x82E073CE
    assert F.build_asset(image) == F.asset()
