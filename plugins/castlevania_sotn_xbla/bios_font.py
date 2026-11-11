"""The BIOS (Shift-JIS) font's Cyrillic for the XBLA port, shipped as ``RAW`` records of ``ps1text_uk.bin``.

The port squeezes every 16-px glyph row to 12 px (``sub_822554A0``): each group of four source pixels
``b0 b1 b2 b3`` becomes three output levels ``3*b0+b1, 2*b1+2*b2, b2+3*b3`` (0..4). A one-pixel vertical stroke in
source column ``4k+1`` or ``4k+2`` turns into a wide half-bright band, so the stock Cyrillic looks crooked.
``squeeze_safe`` redraws a row so that every stroke lands bright: a pixel in column ``4k+1`` or ``4k+2`` is set
in both (one bright output column with faint neighbours), columns ``4k`` and ``4k+3`` stay as they are.

Two glyph stores are written: the 66 Shift-JIS Cyrillic glyphs (``0x8440..0x8491``, 16x15 rows, 30 bytes each)
over their stock place in the symbol table, and eight private cells of the 16x18 Latin-1 block (codes
``0x8600..0x8607``: Ґ Є Ї ґ є ї І і; the letter body sits in rows 3..17 like the table glyphs under their 3-row
top pad). І and і are copies of the stock full-width I and i, which English text keeps.

The glyphs are generated once from the decrypted game image and committed as ``bios_glyphs_uk.bin``::

    python -m plugins.castlevania_sotn_xbla.bios_font <xex_image.bin>
"""
from __future__ import annotations

import os
import struct
import sys
from typing import List

BASE = 0x82000000
RANGE_TABLE = 0x82E04E28   # u16 (first, last) Shift-JIS code pairs, 0xFFFF ends the table
GLYPH_BASE = 0x82E06078    # 30 bytes a glyph, in table order
CYRILLIC_GLYPHS = 0x82E09264  # the first Cyrillic glyph (0x8440)
CYRILLIC_CODES = [*range(0x8440, 0x8461), *range(0x8470, 0x847F), *range(0x8480, 0x8492)]
CYRILLIC_BYTES = len(CYRILLIC_CODES) * 30
LATIN1_BLOCK = 0x82E04E78  # 128 cells of 16x18, 36 bytes each (codes 0x8600..0x867F)
PRIVATE = "ҐЄЇґєїІі"      # cells 0..7 of the Latin-1 block
FULLWIDTH = {"І": 0x8268, "і": 0x8289}
ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bios_glyphs_uk.bin")

# The six Ukrainian-only letters as 16x18 cells, composed from the BIOS font's С с I i Г г.
DRAWN = {
    "Ґ": ["...........#....", "...........#....", "....#########...", "....#...........", "....#...........",
          "....#...........", "....#...........", "....#...........", "....#...........", "....#...........",
          "....#...........", "....#...........", "....#...........", "....#...........", "....#...........",
          "....#...........", "................", "................"],
    "Є": ["................", "................", "................", "................", ".....#####......",
          "...##.....##....", "...#.......#....", "..#.........#...", "..#.............", "..#.............",
          "..#..#####......", "..#.............", "..#.............", "..#.............", "...#.......#....",
          "...##.....##....", ".....#####......", "................"],
    "Ї": [".....##...##....", ".....##...##....", "................", "................", ".......#........",
          ".......#........", ".......#........", ".......#........", ".......#........", ".......#........",
          ".......#........", ".......#........", ".......#........", ".......#........", ".......#........",
          ".......#........", ".......#........", "................"],
    "ґ": ["................", "................", "................", "................", "................",
          "..........#.....", "..........#.....", "....#######.....", "....#...........", "....#...........",
          "....#...........", "....#...........", "....#...........", "....#...........", "....#...........",
          "....#...........", "....#...........", "................"],
    "є": ["................", "................", "................", "................", "................",
          "................", "................", "................", ".....####.......", "....#....#......",
          "...#......#.....", "...#............", "...#.#####......", "...#............", "...#......#.....",
          "....#....#......", ".....####.......", "................"],
    "ї": ["................", "................", "................", "................", ".....##...##....",
          ".....##...##....", "................", "................", ".......#........", ".......#........",
          ".......#........", ".......#........", ".......#........", ".......#........", ".......#........",
          ".......#........", ".......#........", "................"],
}


# Table glyphs redrawn in place of the stock rows (15 rows of 16): the stock з squeezes into a mirrored е.
REDRAWN = {
    0x8478: ["................", "................", "................", "................", "................",
             ".....######.....", "....#......#....", "...........#....", ".......####.....", "...........#....",
             "...........#....", "...#.......#....", "....#......#....", ".....######.....", "................"],
}


def squeeze(row: int) -> List[int]:
    """The port's 16 -> 12 px squeeze of one row: twelve levels 0..4."""
    bits = [row >> (15 - x) & 1 for x in range(16)]
    out = []
    for i in range(0, 16, 4):
        b0, b1, b2, b3 = bits[i:i + 4]
        out += [3 * b0 + b1, 2 * b1 + 2 * b2, b2 + 3 * b3]
    return out


def squeeze_safe(row: int) -> int:
    """A row whose strokes all squeeze bright: columns 4k+1 and 4k+2 are set together or not at all."""
    out = 0
    for g in range(0, 16, 4):
        b0, b1, b2, b3 = ((row >> (15 - g - j)) & 1 for j in range(4))
        m = b1 | b2
        out |= (b0 << (15 - g)) | (m << (14 - g)) | (m << (13 - g)) | (b3 << (12 - g))
    return out


def glyph_address(image: bytes, code: int) -> int:
    k, at = 0, RANGE_TABLE - BASE
    while True:
        first, last = struct.unpack_from(">HH", image, at)
        if first == 0xFFFF:
            raise ValueError(f"BIOS font: no glyph for {code:04X}")
        if first <= code <= last:
            return GLYPH_BASE + (k + code - first) * 30
        k += last - first + 1
        at += 4


def rows_of(image: bytes, code: int) -> List[int]:
    at = glyph_address(image, code) - BASE
    return list(struct.unpack_from(">15H", image, at))


def pack(rows: List[int]) -> bytes:
    return struct.pack(f">{len(rows)}H", *(squeeze_safe(r) for r in rows))


def build_asset(image: bytes) -> bytes:
    """``CYRILLIC_BYTES`` of table glyphs, then the eight private cells (36 bytes each)."""
    out = b"".join(pack(bits(REDRAWN[code]) if code in REDRAWN else rows_of(image, code)) for code in CYRILLIC_CODES)
    for ch in PRIVATE:
        out += pack([0] * 3 + rows_of(image, FULLWIDTH[ch]) if ch in FULLWIDTH else bits(DRAWN[ch]))
    return out


def bits(art: List[str]) -> List[int]:
    return [int(r.replace("#", "1").replace(".", "0"), 2) for r in art]


def asset() -> bytes:
    with open(ASSET, "rb") as f:
        return f.read()


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        data = build_asset(f.read())
    with open(ASSET, "wb") as f:
        f.write(data)
    print(f"{ASSET}: {len(data)} bytes")
