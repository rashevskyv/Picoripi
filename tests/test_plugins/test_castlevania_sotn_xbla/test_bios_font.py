"""Castlevania: Symphony of the Night (XBLA): the squeeze-safe BIOS font glyphs and their committed asset."""
import struct

import pytest

import romhacking_root
from plugins.castlevania_sotn_xbla import bios_font as F

IMAGE = romhacking_root.under(r"Castlevania\Symphony of the Night\Xbox 360\source\xex_image.bin")


def test_squeeze_safe_puts_every_stroke_in_a_bright_output_column():
    assert F.squeeze(0b0100_0000_0000_0000) == [1, 2, 0] + [0] * 9  # a stock stroke in column 1: a dim band
    assert F.squeeze_safe(0b0100_0000_0000_0000) == 0b0110_0000_0000_0000
    assert F.squeeze(F.squeeze_safe(0b0100_0000_0000_0000)) == [1, 4, 1] + [0] * 9
    assert F.squeeze_safe(0b1001_1001_1001_1001) == 0b1001_1001_1001_1001  # columns 4k and 4k+3 stay
    assert F.squeeze_safe(0xFFFF) == 0xFFFF
    for row in range(0, 0x10000, 97):
        safe = F.squeeze_safe(row)
        assert all(level in (0, 1, 3, 4) for level in F.squeeze(safe))


def test_asset_holds_the_cyrillic_table_and_the_private_cells_squeeze_safe():
    data = F.asset()
    assert len(data) == F.CYRILLIC_BYTES + 36 * len(F.PRIVATE) == 66 * 30 + 8 * 36
    rows = struct.unpack(f">{len(data) // 2}H", data)
    assert all(F.squeeze_safe(r) == r for r in rows)
    assert any(rows[:15]) and F.CYRILLIC_GLYPHS + F.CYRILLIC_BYTES == 0x82E09A20
    cell = rows[F.CYRILLIC_BYTES // 2:][:18]  # Ґ: the top pad, then the letter body
    assert cell[:2] != (0, 0) and cell[2] == F.squeeze_safe(0b0000_1111_1111_1000)
    ze = F.CYRILLIC_CODES.index(0x8478) * 15  # з: the redrawn rows, not the stock ones
    assert list(rows[ze:ze + 15]) == F.bits(F.REDRAWN[0x8478])


def test_asset_matches_the_real_image():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    image = IMAGE.read_bytes()
    assert F.glyph_address(image, 0x8440) == F.CYRILLIC_GLYPHS and F.glyph_address(image, 0x8268) == 0x82E073CE
    assert F.build_asset(image) == F.asset()
