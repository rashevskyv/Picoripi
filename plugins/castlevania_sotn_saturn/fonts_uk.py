"""Ukrainian glyphs for the two Saturn fonts of Symphony of the Night (editable source, drawn as ASCII art).

Cell ``i`` of ``UA_CELLS`` is glyph ``0x80 + i`` in both fonts (``codec``): the 8x8 in-game font gets it in
place of a kana cell, the 12x12 menu font in a second table the build patches into the menu code.
Letters that look like a Latin glyph are copied from the stock font so the style matches exactly.

    python -m plugins.castlevania_sotn_saturn.fonts_uk <source/fonts> <translation/fonts> [sheet.png]
"""
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from plugins.castlevania_sotn_xbla.ps1_text import DRAWN, HOMOGLYPHS, UA_CELLS

INK, SHADOW = 0xF, 0x1          # 8x8 font: pixel values of the letter and of its drop shadow
CELL12, CELL8 = 18, 32          # bytes per cell
FIRST = 0x80                    # glyph index of UA_CELLS[0]

# --- 8x8: the XBLA 8-row drawings fit as they are; Й and Ї carry their marks inside the 8 rows -------------
DRAWN8 = dict(DRAWN)
DRAWN8["Й"] = [".#....#.", "..####..", ".#....#.", ".#...##.", ".#..#.#.", ".##...#.", ".#....#.", "........"]
DRAWN8["Ї"] = ["..#..#..", "........", "...###..", "....#...", "....#...", "....#...", "...###..", "........"]

# --- 12x12 (the menu font): capitals rows 0-10, lowercase rows 3-10, descenders row 11, 1-px strokes ------
HOMOGLYPHS12 = {**HOMOGLYPHS, "’": "'"}
_C, _L = 0, 3                   # top row of a capital / a lowercase drawing
DRAWN12: Dict[str, Tuple[int, List[str]]] = {
    "Б": (_C, ["########", "#.......", "#.......", "#.......", "#.......", "######..", "#.....#.", "#......#",
               "#......#", "#.....#.", "######.."]),
    "Г": (_C, ["########"] + ["#......."] * 10),
    "Ґ": (_C, [".......#", "########"] + ["#......."] * 9),
    "Д": (_C, ["..#####.", "..#....#", "..#....#", "..#....#", "..#....#", "..#....#", ".#.....#", ".#.....#",
               ".#.....#", "########", "#......#", "#......#"]),
    "Є": (_C, ["..####..", ".#....#.", "#......#", "#.......", "#.......", "#####...", "#.......", "#.......",
               "#......#", ".#....#.", "..####.."]),
    "Ж": (_C, ["#...#...#", "#...#...#", ".#..#..#.", ".#..#..#.", "..#.#.#..", "...###...", "..#.#.#..",
               ".#..#..#.", ".#..#..#.", "#...#...#", "#...#...#"]),
    "З": (_C, ["..####..", ".#....#.", "#......#", ".......#", "......#.", "...###..", "......#.", ".......#",
               "#......#", ".#....#.", "..####.."]),
    "И": (_C, ["#.......#", "#......##", "#.....#.#", "#....#..#", "#....#..#", "#...#...#", "#...#...#",
               "#..#....#", "#.#.....#", "##......#", "#.......#"]),
    "Ї": (_C, [".#.#.", ".....", "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"]),
    "Й": (_C, [".#.....#.", "..#####..", "#.......#", "#......##", "#.....#.#", "#....#..#", "#...#...#",
               "#..#....#", "#.#.....#", "##......#", "#.......#"]),
    "Л": (_C, ["..######", "..#....#", "..#....#", "..#....#", "..#....#", "..#....#", "..#....#", "..#....#",
               ".#.....#", ".#.....#", "#......#"]),
    "П": (_C, ["########"] + ["#......#"] * 10),
    "У": (_C, ["#......#", "#......#", ".#....#.", ".#....#.", "..#..#..", "..#..#..", "...##...", "...#....",
               "..#.....", ".#......", "##......"]),
    "Ф": (_C, ["...#....", ".#####..", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", ".#####..",
               "...#....", "...#....", "...#...."]),
    "Ц": (_C, ["#.....#."] * 10 + ["########", ".......#"]),
    "Ч": (_C, ["#......#", "#......#", "#......#", "#......#", "#......#", ".#.....#", "..######", ".......#",
               ".......#", ".......#", ".......#"]),
    "Ш": (_C, ["#...#...#"] * 10 + ["#########"]),
    "Щ": (_C, ["#...#...#"] * 10 + ["#########", "........#"]),
    "Ь": (_C, ["#.......", "#.......", "#.......", "#.......", "#.......", "######..", "#.....#.", "#......#",
               "#......#", "#.....#.", "######.."]),
    "Ю": (_C, ["#...###..", "#..#...#.", "#.#.....#", "#.#.....#", "#.#.....#", "###.....#", "#.#.....#",
               "#.#.....#", "#.#.....#", "#..#...#.", "#...###.."]),
    "Я": (_C, ["..######", ".#.....#", "#......#", "#......#", "#......#", ".#.....#", "..######", ".....#.#",
               "....#..#", "...#...#", "###....#"]),
    "б": (0, ["...#####", "..#.....", ".#......", "#.####..", "##....#.", "#......#", "#......#", "#......#",
              "#......#", ".#....#.", "..####.."]),
    "в": (_L, ["######..", "#.....#.", "#.....#.", "######..", "#.....#.", "#......#", "#......#", "######.."]),
    "г": (_L, ["#######."] + ["#......."] * 7),
    "ґ": (2, ["......#.", "#######."] + ["#......."] * 7),
    "д": (_L, ["..#####.", "..#....#", "..#....#", "..#....#", "..#....#", ".#.....#", ".#.....#", "########",
               "#......#"]),
    "є": (_L, ["..####..", ".#....#.", "#......#", "#.......", "#####...", "#.......", ".#....#.", "..####.."]),
    "ж": (_L, ["#...#...#", ".#..#..#.", "..#.#.#..", "...###...", "..#.#.#..", ".#..#..#.", ".#..#..#.",
               "#...#...#"]),
    "з": (_L, [".#####..", "#.....#.", "......#.", "...###..", "......#.", ".......#", "#.....#.", ".#####.."]),
    "и": (_L, ["#......#", "#.....##", "#....#.#", "#...#..#", "#..#...#", "#.#....#", "##.....#", "#......#"]),
    "ї": (0, ["#.#", "#.#", "...", ".#.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."]),
    "й": (0, [".#....#.", "..####..", "........", "#......#", "#.....##", "#....#.#", "#...#..#", "#..#...#",
              "#.#....#", "##.....#", "#......#"]),
    "к": (_L, ["#....##.", "#..##...", "#.#.....", "##......", "#.#.....", "#..#....", "#...##..", "#.....##"]),
    "л": (_L, ["..######", "..#....#", "..#....#", "..#....#", "..#....#", ".#.....#", ".#.....#", "#......#"]),
    "м": (_L, ["#.......#", "##.....##", "#.#...#.#", "#.#...#.#", "#..#.#..#", "#...#...#", "#.......#",
               "#.......#"]),
    "н": (_L, ["#......#", "#......#", "#......#", "########", "#......#", "#......#", "#......#", "#......#"]),
    "п": (_L, ["########"] + ["#......#"] * 7),
    "т": (_L, ["#######."] + ["...#...."] * 7),
    "ф": (0, ["...#....", "...#....", "...#....", ".#####..", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.",
              "#..#..#.", ".#####..", "...#....", "...#...."]),
    "ц": (_L, ["#.....#."] * 7 + ["########", ".......#"]),
    "ч": (_L, ["#......#", "#......#", "#......#", ".#.....#", "..######", ".......#", ".......#", ".......#"]),
    "ш": (_L, ["#...#...#"] * 7 + ["#########"]),
    "щ": (_L, ["#...#...#"] * 7 + ["#########", "........#"]),
    "ь": (_L, ["#.......", "#.......", "#.......", "######..", "#.....#.", "#......#", "#.....#.", "######.."]),
    "ю": (_L, ["#...###..", "#..#...#.", "#.#.....#", "###.....#", "#.#.....#", "#.#.....#", "#..#...#.",
               "#...###.."]),
    "я": (_L, [".#######", "#......#", "#......#", ".#######", "....#..#", "...#...#", "..#....#", ".#.....#"]),
    "«": (4, ["....#..#", "...#..#.", "..#..#..", ".#..#...", "..#..#..", "...#..#.", "....#..#"]),
    "»": (4, ["#..#....", ".#..#...", "..#..#..", "...#..#.", "..#..#..", ".#..#...", "#..#...."]),
    "—": (6, ["##########"]),
    "…": (9, ["##.##.##.", "##.##.##."]),
}


def _rows12(ch: str, stock: bytes) -> List[str]:
    if ch in HOMOGLYPHS12:
        return cell12_rows(stock, ord(HOMOGLYPHS12[ch]) - 0x20)
    top, rows = DRAWN12[ch]
    rows = [r.ljust(12, ".") for r in rows]
    return (["." * 12] * top + rows + ["." * 12] * 12)[:12]


def cell12_rows(font: bytes, index: int) -> List[str]:
    bits = "".join(f"{b:08b}" for b in font[index * CELL12:(index + 1) * CELL12])
    return [bits[y * 12:(y + 1) * 12].replace("0", ".").replace("1", "#") for y in range(12)]


def _pack12(rows: List[str]) -> bytes:
    return int("".join(rows).replace(".", "0").replace("#", "1"), 2).to_bytes(CELL12, "big")


def menu_cells_uk(stock: bytes) -> bytes:
    """The 12x12 cells of UA_CELLS (glyphs 0x80..), 18 bytes each: the table the build adds to the menu code."""
    return b"".join(_pack12(_rows12(ch, stock)) for ch in UA_CELLS)


def cell8_values(font: bytes, index: int) -> List[List[int]]:
    blob = font[index * CELL8:(index + 1) * CELL8]
    return [[(blob[y * 4 + x // 2] >> (0 if x & 1 else 4)) & 0xF for x in range(8)] for y in range(8)]


def _draw8(rows: List[str]) -> List[List[int]]:
    ink = {(x, y) for y, row in enumerate(rows) for x, px in enumerate(row) if px == "#"}
    return [[INK if (x, y) in ink else SHADOW if (x - 1, y - 1) in ink else 0 for x in range(8)] for y in range(8)]


def _pack8(values: List[List[int]]) -> bytes:
    return bytes((row[x] << 4) | row[x + 1] for row in values for x in range(0, 8, 2))


def game_font_uk(stock: bytes) -> bytes:
    """SYSTEM_8x8.BIN with UA_CELLS drawn into the cells 0x80.. (kana cells the English build never shows)."""
    out = bytearray(stock)
    for i, ch in enumerate(UA_CELLS):
        if ch in HOMOGLYPHS:
            values = cell8_values(stock, ord(HOMOGLYPHS[ch]) - 0x20)
        else:
            values = _draw8(DRAWN8[ch])
        at = (FIRST + i) * CELL8
        out[at:at + CELL8] = _pack8(values)
    return bytes(out)


def sheet(stock12: bytes, stock8: bytes, path: Path, scale: int = 3) -> None:
    """A PNG of every Ukrainian cell of both fonts (plus the stock A-Z row for comparison), ``scale`` times."""
    from PIL import Image
    per_row = 16
    rows12 = [cell12_rows(stock12, ord(c) - 0x20) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    rows12 += [_rows12(ch, stock12) for ch in UA_CELLS]
    cyr8 = game_font_uk(stock8)
    cells8 = [cell8_values(stock8, ord(c) - 0x20) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    cells8 += [cell8_values(cyr8, FIRST + i) for i in range(len(UA_CELLS))]
    lines12 = -(-len(rows12) // per_row)
    lines8 = -(-len(cells8) // per_row)
    img = Image.new("RGB", (per_row * 13 + 1, lines12 * 13 + 2 + lines8 * 13 + 1), (40, 40, 48))
    px = img.load()
    for n, rows in enumerate(rows12):
        ox, oy = 1 + (n % per_row) * 13, 1 + (n // per_row) * 13
        for y, row in enumerate(rows):
            for x, p in enumerate(row):
                px[ox + x, oy + y] = (255, 255, 255) if p == "#" else (0, 0, 0)
    top8 = lines12 * 13 + 2
    grey = {INK: (255, 255, 255), SHADOW: (90, 90, 110), 0: (0, 0, 0)}
    for n, values in enumerate(cells8):
        ox, oy = 1 + (n % per_row) * 13, top8 + (n // per_row) * 13
        for y, row in enumerate(values):
            for x, v in enumerate(row):
                px[ox + x, oy + y] = grey.get(v, (200, 60, 60))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.resize((img.width * scale, img.height * scale), Image.NEAREST).save(path)


def main(argv: List[str]) -> int:
    source, target = Path(argv[0]), Path(argv[1])
    stock12 = (source / "MENU_12x12.BIN").read_bytes()
    stock8 = (source / "SYSTEM_8x8.BIN").read_bytes()
    target.mkdir(parents=True, exist_ok=True)
    (target / "MENU_12x12_UA.BIN").write_bytes(menu_cells_uk(stock12))
    (target / "SYSTEM_8x8.BIN").write_bytes(game_font_uk(stock8))
    if len(argv) > 2:
        sheet(stock12, stock8, Path(argv[2]))
    print(f"{len(UA_CELLS)} cells: MENU_12x12_UA.BIN, SYSTEM_8x8.BIN written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
