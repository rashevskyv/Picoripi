"""The BIOS (Shift-JIS) font's Cyrillic for the XBLA port, shipped as ``RAW`` records of ``ps1text_uk.bin``.

The port draws the tall text 12 px wide (``sub_822554A0``, two shades for Ukrainian): of each four source columns
``c0 c1 c2 c3`` the screen shows ``c0, c1|c2, c3``; in modes 0 and 3 the rows are 1:1, in modes 1 and 2 rows
``r3`` and ``r4`` of each group of eight merge into one. The Ukrainian glyphs are designed at those 12 columns
(``narrow`` thins the stock 16-column rows to one-pixel strokes, ``DESIGN`` holds hand-drawn ones) and stored as
16 columns with the middle column of each triple doubled (``widen``: ``d0 d1 d1 d2``), so the screen shows the
design exactly. ``shown`` and ``shown_rows`` are the port's rule, for tests and the glyph sheet.

Two glyph stores are written: the 66 Shift-JIS Cyrillic glyphs (``0x8440..0x8491``, 16x15 rows, 30 bytes each)
over their stock place in the symbol table, and eight private cells of the 16x18 Latin-1 block (codes
``0x8600..0x8607``: Ґ Є Ї ґ є ї І і; the letter body sits in rows 3..17 like the table glyphs under their 3-row
top pad). І and і are the stock full-width I and i, which English text keeps.

The glyphs are generated once from the decrypted game image and committed as ``bios_glyphs_uk.bin``::

    python -m plugins.castlevania_sotn_xbla.bios_font <xex_image.bin>              # the asset
    python -m plugins.castlevania_sotn_xbla.bios_font <xex_image.bin> <sheet.png>  # the asset and the sheet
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
CYRILLIC_NAMES = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ" "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
CYRILLIC_BYTES = len(CYRILLIC_CODES) * 30
LATIN1_BLOCK = 0x82E04E78  # 128 cells of 16x18, 36 bytes each (codes 0x8600..0x867F)
PRIVATE = "ҐЄЇґєїІі"      # cells 0..7 of the Latin-1 block
FULLWIDTH = {"І": 0x8268, "і": 0x8289}
ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bios_glyphs_uk.bin")

# The six Ukrainian-only letters as 16x18 cells, composed from the BIOS font's С с I i Г г (narrowed at build).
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

# Table glyphs hand-drawn at the port's 12 columns (15 rows): the stock strokes do not thin well.
DESIGN = {
    0x8447: ["............", ".#...#...#..", ".#...#...#..", "..#..#..#...", "..#..#..#...", "...#.#.#....",  # Ж
             "....###.....", "...#.#.#....", "..#..#..#...", "..#..#..#...", ".#...#...#..", ".#...#...#..",
             "#....#....#.", "#....#....#.", "............"],
    0x8448: ["............", "...####.....", "..#....#....", ".#.....#....", ".......#....", "......#.....",  # З
             "....###.....", "......#.....", ".......#....", ".......#....", ".#.....#....", ".#.....#....",
             "..#...#.....", "...###......", "............"],
    0x844A: ["...#...#....", "....###.....", "............", "..#.....#...", "..#....##...", "..#...#.#...",  # Й
             "..#...#.#...", "..#..#..#...", "..#.#...#...", "..#.#...#...", "..##....#...", "..##....#...",
             "..#.....#...", "..#.....#...", "............"],
    0x844C: ["............", "...#####....", "...#...#....", "...#...#....", "...#...#....", "...#...#....",  # Л
             "...#...#....", "...#...#....", "...#...#....", "...#...#....", "...#...#....", "...#...#....",
             "..#....#....", ".#.....#....", "............"],
    0x844D: ["............", ".#.......#..", ".##.....##..", ".#.#...#.#..", ".#.#...#.#..", ".#..#.#..#..",  # М
             ".#..#.#..#..", ".#...#...#..", ".#.......#..", ".#.......#..", ".#.......#..", ".#.......#..",
             ".#.......#..", ".#.......#..", "............"],
    0x8477: ["............", "............", "............", "............", "............", ".#...#...#..",  # ж
             "..#..#..#...", "..#..#..#...", "...#####....", "..#..#..#...", "..#..#..#...", ".#...#...#..",
             ".#...#...#..", ".#...#...#..", "............"],
    0x8478: ["............", "............", "............", "............", "............", "...####.....",  # з
             "..#....#....", ".......#....", "....###.....", ".......#....", ".......#....", ".#.....#....",
             "..#...#.....", "...####.....", "............"],
    0x847C: ["............", "............", "............", "............", "............", "...#####....",  # л
             "...#...#....", "...#...#....", "...#...#....", "...#...#....", "...#...#....", "...#...#....",
             "..#....#....", ".#.....#....", "............"],
    0x847D: ["............", "............", "............", "............", "............", ".#.......#..",  # м
             ".##.....##..", ".#.#...#.#..", ".#.#...#.#..", ".#..#.#..#..", ".#...#...#..", ".#.......#..",
             ".#.......#..", ".#.......#..", "............"],
}


def narrow(row: int) -> int:
    """A stock 16-column row at 12 columns: a run of one or two pixels becomes one pixel at its centre, a longer
    run keeps its ends (column x -> 3x/4)."""
    bits = [(row >> (15 - x)) & 1 for x in range(16)]
    out = x = 0
    while x < 16:
        if not bits[x]:
            x += 1
            continue
        start = x
        while x < 16 and bits[x]:
            x += 1
        end = x - 1
        lo, hi = ((start + end) * 3 // 8,) * 2 if end - start < 2 else (start * 3 // 4, end * 3 // 4)
        for c in range(lo, hi + 1):
            out |= 1 << (11 - c)
    return out


def widen(row12: int) -> int:
    """The stored 16 columns of a 12-column design: ``d0 d1 d1 d2`` of each triple."""
    out = 0
    for g in range(4):
        d0, d1, d2 = ((row12 >> (11 - 3 * g - j)) & 1 for j in range(3))
        out |= (d0 << (15 - 4 * g)) | (d1 << (14 - 4 * g)) | (d1 << (13 - 4 * g)) | (d2 << (12 - 4 * g))
    return out


def shown(row16: int) -> int:
    """The port's columns of a stored row: ``c0, c1|c2, c3`` of each four."""
    out = 0
    for g in range(4):
        c0, c1, c2, c3 = ((row16 >> (15 - 4 * g - j)) & 1 for j in range(4))
        out |= (c0 << (11 - 3 * g)) | ((c1 | c2) << (10 - 3 * g)) | (c3 << (9 - 3 * g))
    return out


def shown_rows(rows: List[int], merged: bool) -> List[int]:
    """The port's rows: 1:1 (modes 0 and 3) or, when ``merged`` (modes 1 and 2), rows 3 and 4 of each eight as one."""
    if not merged:
        return list(rows)
    out = []
    for i, r in enumerate(rows):
        if i % 8 == 4:
            out[-1] |= r
        else:
            out.append(r)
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


def design(image: bytes, code: int) -> List[int]:
    """A table glyph at 12 columns: its hand-drawn design or the narrowed stock rows."""
    return bits(DESIGN[code]) if code in DESIGN else [narrow(r) for r in rows_of(image, code)]


def private_design(image: bytes, ch: str) -> List[int]:
    """A private cell (18 rows) at 12 columns."""
    rows = [0] * 3 + rows_of(image, FULLWIDTH[ch]) if ch in FULLWIDTH else bits(DRAWN[ch])
    return [narrow(r) for r in rows]


def pack(rows12: List[int]) -> bytes:
    return struct.pack(f">{len(rows12)}H", *(widen(r) for r in rows12))


def build_asset(image: bytes) -> bytes:
    """``CYRILLIC_BYTES`` of table glyphs, then the eight private cells (36 bytes each)."""
    out = b"".join(pack(design(image, code)) for code in CYRILLIC_CODES)
    return out + b"".join(pack(private_design(image, ch)) for ch in PRIVATE)


def bits(art: List[str]) -> List[int]:
    return [int(r.replace("#", "1").replace(".", "0"), 2) for r in art]


def asset() -> bytes:
    with open(ASSET, "rb") as f:
        return f.read()


def asset_glyphs(data: bytes) -> List[tuple]:
    """(name, stored rows) of every glyph in the asset: the 66 table glyphs, then the private cells."""
    out = [(CYRILLIC_NAMES[i], list(struct.unpack_from(">15H", data, i * 30))) for i in range(len(CYRILLIC_CODES))]
    for i, ch in enumerate(PRIVATE):
        out.append((ch, list(struct.unpack_from(">18H", data, CYRILLIC_BYTES + i * 36))))
    return out


def sheet(image: bytes, data: bytes, path: str) -> None:
    """The glyph sheet: per glyph the stock 16 columns, then what the port shows of the stored glyph in modes 0/3
    (rows 1:1) and in modes 1/2 (rows 3|4 of each eight merged)."""
    from PIL import Image, ImageDraw

    scale, cols = 4, 11
    glyphs = asset_glyphs(data)
    stock = [rows_of(image, code) for code in CYRILLIC_CODES]
    stock += [[0] * 3 + rows_of(image, FULLWIDTH[ch]) if ch in FULLWIDTH else bits(DRAWN[ch]) for ch in PRIVATE]
    cw, ch_ = (16 + 2 + 12 + 2 + 12 + 4) * scale, 19 * scale + 14
    im = Image.new("RGB", (cols * cw + 10, (len(glyphs) + cols - 1) // cols * ch_ + 40), (24, 26, 60))
    px, draw = im.load(), ImageDraw.Draw(im)
    draw.text((6, 4), "per glyph: stock 16 px | shown in modes 0/3 (12 px, rows 1:1) | shown in modes 1/2 "
                      "(rows 3|4 of each 8 merged)   -- sub_822554A0 with the port's two-shade table", fill=(255, 220, 120))

    def put(rows, width, x0, y0, colour):
        for y, r in enumerate(rows):
            for x in range(width):
                if r >> (width - 1 - x) & 1:
                    for dy in range(scale):
                        for dx in range(scale):
                            px[x0 + x * scale + dx, y0 + y * scale + dy] = colour

    for i, (name, rows) in enumerate(glyphs):
        x0, y0 = 6 + (i % cols) * cw, 30 + (i // cols) * ch_
        draw.text((x0, y0 - 11), name, fill=(180, 180, 200))
        put(stock[i], 16, x0, y0, (150, 150, 170))
        put([shown(r) for r in rows], 12, x0 + 18 * scale, y0, (255, 255, 255))
        put(shown_rows([shown(r) for r in rows], True), 12, x0 + 32 * scale, y0, (255, 240, 200))
    im.save(path)


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        image_bytes = f.read()
    built = build_asset(image_bytes)
    with open(ASSET, "wb") as f:
        f.write(built)
    print(f"{ASSET}: {len(built)} bytes")
    if len(sys.argv) > 2:
        sheet(image_bytes, built, sys.argv[2])
        print(sys.argv[2])
