"""The orange button and column labels of the Saturn title menus (``title/TITLE_MENUS.BIN``) in Ukrainian.

The eight menu screens are VDP2 tile maps (the ``tilemap`` texture format, ``texture_sources.json``). The words
"Select", "Decide", "Cancel", "Input", "System RAM" and "Cartridge RAM" are cells of palette 8 drawn in one small
font: a 1-px stroke (index 1), a dark outline to its right and below (2) and a light pixel at its top-left corners
(8). The file carries no Latin glyph: ``glyphs`` cuts them out of the stock labels, and the Ukrainian letters are
drawn here as stroke masks (``STROKES``, editable ASCII art) and shaded by the rule the stock letters follow
(``Shader``: the outline value is a function of the stroke pixels around it, learnt from the stock glyphs).
``LABELS`` places every word; ``compose`` clears the stock word and writes the new one into the screen pictures,
which ``tilemap.write`` packs back into cells (the same path the Textures window uses).

    python -m plugins.castlevania_sotn_saturn.title_labels <source/title/TITLE_MENUS.BIN> <translation/title>

writes ``TITLE_MENUS.BIN`` and ``labels/<screen>_<word>.png`` (stock and new, 3x) there.
"""
from __future__ import annotations

import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from PIL import Image

from core.texture_formats import tilemap

PAL = 8                                    # the labels' palette
STROKE, SHADOW, LIGHT = 1, 2, 8            # the font's three pixel values
GLYPH_H = 14                               # rows of a glyph box from the capital's top row
CAP, LOW = 0, 3                            # top row of a capital / a lowercase drawing

# (screen, x, y, width, height of the box the stock word is cleared from, English, Ukrainian[, draw x]): the new
# word's capitals' row starts at y (at x unless a draw x is given: one, or one per line); a "\n" starts a second
# line LINE px lower.
LABELS: List[tuple] = (
    [(s, 56, 210, 44, 13, "Select", "Вибір") for s in (0, 1, 5, 7)]
    + [(s, 160, 210, 45, 13, "Decide", "Обрати") for s in (0, 1, 5, 7)]
    + [(s, 240, 210, 45, 13, "Cancel", "Назад") for s in (0, 1, 5, 7)]
    + [(4, 56, 218, 44, 13, "Select", "Вибір"), (4, 160, 218, 45, 13, "Decide", "Обрати"),
       (4, 240, 218, 45, 13, "Cancel", "Назад"),
       (6, 48, 194, 44, 13, "Select", "Вибір"), (6, 72, 210, 45, 13, "Decide", "Обрати")]
    + [(s, 224, 42, 44, 13, "Select", "Вибір") for s in (2, 3)]
    + [(s, 248, 58, 37, 14, "Input", "Ввести") for s in (2, 3)]
    + [(s, 224, 74, 45, 13, "Cancel", "Назад") for s in (2, 3)]
    + [(s, 232, 90, 45, 13, "Decide", "Обрати") for s in (2, 3)]
    # the column headings sit in frame boxes too narrow for the words on one line: the boxes grow one cell row
    # taller (TALLER_BOXES) and the headings take two lines, as the data copy screen stacks them
    + [(s, 32, 80, 82, 24, "System RAM", "Системна\nпам’ять", (43, 50)) for s in (1, 5, 7)]
    + [(s, 160, 80, 98, 24, "Cartridge RAM", "Пам’ять\nкартриджа", (182, 172)) for s in (1, 5, 7)]
    # the data copy screen stacks the words over two 48-px slot boxes (x 16-64 and 72-120): centred over them
    + [(4, 8, 74, 48, 14, "System", "Системна", 11), (4, 24, 90, 24, 12, "RAM", "пам’ять", 19),
       (4, 56, 74, 74, 14, "Cartridge", "Пам’ять", 75), (4, 80, 90, 24, 12, "RAM", "картриджа", 64)]
)
LINE = 11                                  # px from one line's capitals' row to the next one's
# The heading boxes of the data select / delete screens (cell rows 9-12, columns 3-36): the bottom border row
# moves one row down and the new third interior row gets a plain bar at each box edge (cell 0x2D2 of palette 2,
# mirrored on the right side), checked against the stock corner cells before the edit.
TALLER_BOXES = {1: (9, 12), 5: (9, 12), 7: (9, 12)}      # screen -> (top border row, bottom border row)
BOX_COLS = (3, 36)
BAR, BAR_MIRRORED = 0x22D2, 0x26D2
BOX_CORNERS = {(9, 3): 0x2300, (9, 36): 0x2700, (12, 3): 0x22BD, (12, 36): 0x26BD}
# where the Latin glyphs are cut from: screen, x, y, width, height, word (the box starts at the capitals' row)
STOCK_WORDS = [(0, 56, 210, 44, 13, "Select"), (0, 160, 210, 45, 13, "Decide"), (0, 240, 210, 45, 13, "Cancel"),
               (1, 160, 82, 98, 14, "Cartridge RAM"), (2, 248, 58, 37, 14, "Input"), (4, 8, 74, 48, 14, "System")]
HOMOGLYPHS = {"а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i",
              "А": "A", "В": "B", "Е": "E", "І": "I", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P",
              "С": "C", "Т": "T", "Х": "X"}
SPACE = 6                                  # px between words (the stock "System RAM" leaves 8)

# Ukrainian letters as stroke masks (top row, rows): capitals 11 rows from CAP, lowercase 7 rows from LOW,
# round shapes one row more, descenders two rows more. Column 0 is the leftmost stroke.
STROKES: Dict[str, Tuple[int, List[str]]] = {
    "В": (CAP, ["######.", "#.....#", "#.....#", "#.....#", "######.", "#.....#", "#.....#", "#.....#", "#.....#",
                "#.....#", "######."]),
    "Н": (CAP, ["#.....#"] * 5 + ["#######"] + ["#.....#"] * 5),
    "О": (CAP, [".#####.", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#",
                "#.....#", ".#####."]),
    "П": (CAP, ["#######"] + ["#.....#"] * 10),
    "и": (LOW, ["#....#", "#....#", "#...##", "#..#.#", "#.#..#", "##...#", "#....#"]),
    "н": (LOW, ["#....#", "#....#", "#....#", "######", "#....#", "#....#", "#....#"]),
    "п": (LOW, ["######", "#....#", "#....#", "#....#", "#....#", "#....#", "#....#"]),
    "м": (LOW, ["#....#", "##..##", "#.##.#", "#.##.#", "#....#", "#....#", "#....#"]),
    "т": (LOW, ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."]),
    "к": (LOW, ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"]),
    "в": (LOW, ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."]),
    "ь": (LOW, ["#....", "#....", "#....", "####.", "#...#", "#...#", "####."]),
    "я": (LOW, [".####", "#...#", "#...#", ".####", "..#.#", ".#..#", "#...#"]),
    "з": (LOW, [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."]),
    "ж": (LOW, ["#.#.#", "#.#.#", ".###.", "..#..", ".###.", "#.#.#", "#.#.#"]),
    "д": (LOW, [".####", ".#..#", ".#..#", ".#..#", ".#..#", "#...#", "#####", "#...#", "#...#"]),
    "б": (CAP, [".#####", "#.....", "#.....", "#####.", "#....#", "#....#", "#....#", "#....#", "#....#", "#....#",
                ".####."]),
    "’": (CAP + 2, ["##", ".#", "#."]),
}

Glyph = List[str]                          # rows of hex digits / '.' (GLYPH_H rows, the shadow column included)


def _params() -> dict:
    sources = json.loads((Path(__file__).parent / "texture_sources.json").read_text(encoding="utf-8"))
    return next(e for e in sources if e["path"] == "title/TITLE_MENUS.BIN")["params"]


def _palette(params: dict) -> List[tuple]:
    return tilemap._palettes(tilemap._entries(b"", params)[0])[PAL]


def _grid(image: Image.Image, colour_index: Dict[tuple, int], x: int, y: int, w: int, h: int) -> List[List[int]]:
    px = image.load()
    return [[colour_index.get(px[x + i, y + j], 0) for i in range(w)] for j in range(h)]


def _ink_columns(grid: List[List[int]]) -> List[Tuple[int, int]]:
    """[(start, end)] runs of columns with stroke or light pixels (letters touch only through their shadows)."""
    runs, start = [], None
    cols = [any(v in (STROKE, LIGHT) for v in col) for col in zip(*grid)] + [False]
    for i, on in enumerate(cols):
        if on and start is None:
            start = i
        elif not on and start is not None:
            runs.append((start, i))
            start = None
    return runs


def glyphs(images: Sequence[Image.Image], palette: Sequence[tuple]) -> Dict[str, Glyph]:
    """The Latin letters of the stock labels, each with its shadow column, GLYPH_H rows from the capitals' row."""
    index = {tuple(c): i for i, c in enumerate(palette) if i}
    out: Dict[str, Glyph] = {}
    for screen, x, y, w, h, word in STOCK_WORDS:
        grid = _grid(images[screen], index, x, y, w, GLYPH_H)
        runs = _ink_columns(grid)
        letters = word.replace(" ", "")
        if len(runs) != len(letters):
            raise ValueError(f"screen {screen} {word!r}: {len(runs)} letters found, {len(letters)} expected")
        for ch, (a, b) in zip(letters, runs):
            out.setdefault(ch, ["".join("." if v == 0 else "%x" % v for v in row[a:b + 1]) for row in grid])
    return out


class Shader:
    """The outline of a stroke mask, as the stock letters draw it: each non-stroke pixel's value is looked up by
    the stroke pixels in the 5x5 around it (learnt from the stock glyphs), by the 3x3 when the 5x5 is new, and by
    the plain rule (dark right/below, light top-left) when both are."""

    def __init__(self, stock: Dict[str, Glyph]):
        self.tables: Dict[int, Dict[tuple, Counter]] = {1: defaultdict(Counter), 2: defaultdict(Counter)}
        for rows in stock.values():
            mask = [[c == "1" for c in row] for row in rows]
            for y, row in enumerate(rows):
                for x, c in enumerate(row):
                    if c != "1":
                        for r in (1, 2):
                            self.tables[r][self._key(mask, x, y, r)][0 if c == "." else int(c, 16)] += 1

    @staticmethod
    def _key(mask: List[List[bool]], x: int, y: int, r: int) -> tuple:
        h, w = len(mask), len(mask[0])
        return tuple(0 <= x + dx < w and 0 <= y + dy < h and mask[y + dy][x + dx]
                     for dy in range(-r, r + 1) for dx in range(-r, r + 1))

    def shade(self, mask: List[List[bool]]) -> List[List[int]]:
        out = []
        for y, row in enumerate(mask):
            line = []
            for x, on in enumerate(row):
                if on:
                    line.append(STROKE)
                    continue
                for r in (2, 1):
                    seen = self.tables[r].get(self._key(mask, x, y, r))
                    if seen:
                        line.append(seen.most_common(1)[0][0])
                        break
                else:
                    near = self._key(mask, x, y, 1)
                    line.append(SHADOW if any(near[i] for i in (0, 1, 2, 3)) else
                                LIGHT if any(near[i] for i in (5, 7, 8)) else 0)
            out.append(line)
        return out


def draw(ch: str, shader: Shader) -> Glyph:
    """A Ukrainian letter as a glyph: its strokes on a 1-px margin, shaded, cut like the stock letters."""
    top, rows = STROKES[ch]
    w = max(len(r) for r in rows)
    mask = [[False] * (w + 2) for _ in range(GLYPH_H)]
    for j, r in enumerate(rows):
        for i, c in enumerate(r):
            mask[top + j][i + 1] = c == "#"
    values = shader.shade(mask)
    cols = [any(v in (STROKE, LIGHT) for v in col) for col in zip(*values)]
    a, b = cols.index(True), len(cols) - cols[::-1].index(True)
    return ["".join("." if v == 0 else "%x" % v for v in row[a:b + 1]) for row in values]


def font(stock: Dict[str, Glyph]) -> Dict[str, Glyph]:
    """Every letter the labels need: stock look-alikes by their Latin cell, the rest drawn here."""
    shader = Shader(stock)
    out = dict(stock)
    for ua, latin in HOMOGLYPHS.items():
        if latin in stock:
            out[ua] = stock[latin]
    for ch in STROKES:
        out[ch] = draw(ch, shader)
    return out


def width(text: str, glyphs: Dict[str, Glyph]) -> int:
    return max(sum(SPACE if ch == " " else len(glyphs[ch][0]) for ch in line) for line in text.split("\n"))


def paint(image: Image.Image, palette: Sequence[tuple], glyphs: Dict[str, Glyph], x, y: int, text: str) -> None:
    """Draw ``text`` with its capitals' row at ``y`` (each further line LINE px lower) from ``x`` (one per line
    when a tuple)."""
    px = image.load()
    for n, line in enumerate(text.split("\n")):
        at = x[n] if isinstance(x, tuple) else x
        for ch in line:
            if ch == " ":
                at += SPACE
                continue
            rows = glyphs[ch]
            for j, row in enumerate(rows):
                for i, c in enumerate(row):
                    if c != ".":
                        px[at + i, y + j] = palette[int(c, 16)]
            at += len(rows[0])
        y += LINE


def _taller_boxes(patched: bytearray, entry: dict, screen: int) -> None:
    top, bottom = TALLER_BOXES[screen]
    at = lambda row, col: entry["map_offset"] + (row * entry["cols"] + col) * 2
    for (row, col), name in BOX_CORNERS.items():
        if struct.unpack_from(">H", patched, at(row, col))[0] != name:
            raise ValueError(f"screen {screen}: no heading box corner at row {row}, column {col}")
    a, b = BOX_COLS
    patched[at(bottom + 1, a):at(bottom + 1, b + 1)] = patched[at(bottom, a):at(bottom, b + 1)]
    for col in range(a, b + 1):
        struct.pack_into(">H", patched, at(bottom, col), entry["blank"])
    for col, name in ((3, BAR), (15, BAR_MIRRORED), (18, BAR), (36, BAR_MIRRORED)):
        struct.pack_into(">H", patched, at(bottom, col), name)


def compose(data: bytes, params: dict | None = None) -> Tuple[bytes, Dict[int, Image.Image], Dict[int, Image.Image]]:
    """``(TITLE_MENUS.BIN with the Ukrainian labels, stock screens, new screens)``."""
    params = params or _params()
    palette = _palette(params)
    stock = [t.image for t in tilemap.read(data, params)]
    glyph_set = font(glyphs(stock, palette))
    entries = tilemap._entries(data, params)
    patched = bytearray(data)
    for screen in TALLER_BOXES:
        _taller_boxes(patched, entries[screen], screen)
    new = {i: t.image for i, t in enumerate(tilemap.read(bytes(patched), params))}
    for screen, x, y, w, h, *_ in LABELS:         # clear every stock word first: a label may spill into a neighbour's box
        new[screen].paste(tilemap.CLEAR, (x, y, x + w, y + h))
    for screen, x, y, w, h, english, ukrainian, *draw_x in LABELS:
        image = new[screen]
        at = draw_x[0] if draw_x else x
        right = max([x + w] + [(at[n] if isinstance(at, tuple) else at) + width(line, glyph_set)
                               for n, line in enumerate(ukrainian.split("\n"))])
        if right > image.width:
            raise ValueError(f"screen {screen} {ukrainian!r}: ends at {right} px, past the screen")
        paint(image, palette, glyph_set, at, y, ukrainian)
        entry = entries[screen]         # blank cells under a label get a palette-8 name: the writer keeps the
        # palette of the cell it redraws, so no neighbour's palette is chosen for the new pixels
        for row in range(y // 8, (y + h - 1) // 8 + 1):
            for col in range(x // 8, (right - 1) // 8 + 1):
                at = entry["map_offset"] + (row * entry["cols"] + col) * 2
                if struct.unpack_from(">H", patched, at)[0] == entry["blank"]:
                    struct.pack_into(">H", patched, at, tilemap._name_of(entry, 0, PAL))
    out = tilemap.write(bytes(patched), new, params)
    back = [t.image for t in tilemap.read(out, params)]
    for i, img in new.items():
        if back[i].tobytes() != img.tobytes():
            a, b = img.load(), back[i].load()
            cells = sorted({(x // 8, y // 8) for y in range(img.height) for x in range(img.width) if a[x, y] != b[x, y]})
            raise ValueError(f"screen {i}: the packed cells do not show the composed picture at cells "
                             f"(column, row) {cells[:12]}")
    return out, dict(enumerate(stock)), new


def previews(stock: Dict[int, Image.Image], new: Dict[int, Image.Image], folder: Path, scale: int = 3) -> None:
    """``labels/<screen>_<word>.png``: the stock box over the new one, and ``sheet.png`` with all of them."""
    folder.mkdir(parents=True, exist_ok=True)
    tiles = []
    for screen, x, y, w, h, english, ukrainian, *_ in LABELS:
        box = (x - 2, y - 2, x + max(w, 140) + 2, y + h + 2)
        pair = Image.new("RGBA", ((box[2] - box[0]) * scale, (box[3] - box[1]) * 2 * scale + scale), (40, 40, 60, 255))
        for k, source in enumerate((stock, new)):
            crop = source[screen].crop(box).resize(((box[2] - box[0]) * scale, (box[3] - box[1]) * scale), Image.NEAREST)
            pair.alpha_composite(crop, (0, k * ((box[3] - box[1]) * scale + scale)))
        pair.save(folder / f"{screen}_{english.replace(' ', '_')}.png")
        tiles.append(pair)
    sheet = Image.new("RGBA", (max(t.width for t in tiles), sum(t.height + scale for t in tiles)), (40, 40, 60, 255))
    at = 0
    for t in tiles:
        sheet.alpha_composite(t, (0, at))
        at += t.height + scale
    sheet.save(folder / "sheet.png")


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    source, target = Path(argv[0]), Path(argv[1])
    out, stock, new = compose(source.read_bytes())
    target.mkdir(parents=True, exist_ok=True)
    (target / "TITLE_MENUS.BIN").write_bytes(out)
    previews(stock, new, target / "labels")
    print(f"{target / 'TITLE_MENUS.BIN'}: {len(LABELS)} labels, {len(out)} bytes; previews in {target / 'labels'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
