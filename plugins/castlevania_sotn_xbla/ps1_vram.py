"""``ps1vram_uk.bin``: the Ukrainian art of the file select screen and the HUD plates, written over the PS1 VRAM
by the recomp.

The PS1 side keeps its textures in a 1024 x 512 VRAM of 16-bit halfwords; a 4-bit texture packs four texels in a
halfword, the left texel in the low nibble. The file lists rectangles of it (little-endian: ``SOTNPS1V``, u32 version
1, u32 n, then per record u16 x, y, w, h in halfwords, u32 FNV-1a of the first stock row, u32 FNV-1a of the whole
stock rectangle, then w*h big-endian halfwords). The port writes a record over the VRAM while the Ukrainian slot is
active and the VRAM holds the stock rectangle; the file carries no stock pixel, only the two hashes.

Records built here:

- the five gothic labels (``LABELS``: 128 x 32 texels each) from ``labels/<name>.png``, palette-indexed images whose
  index is the texel's nibble in the labels' CLUT (``PALETTE``, the 16 halfwords at VRAM 304,240). The pictures were
  drawn by image generation in the stock style and quantized with ``quantize``;
- the Ukrainian 8 x 8 cells of the screen's own font sheet (VRAM 896,0: 16 x 16 cells; a second copy at y 256).
  Its cells 0x60..0xDF are the kana rows, which no English text of the screen uses; ``ps1_text.SEL_CODE`` writes the
  hint lines with these codes, and the cells are drawn here in the stock 8 x 8 style (``ps1_text.DRAWN``; Latin
  look-alikes are written with the sheet's own Latin cell, so the file carries no stock pixel). A line too
  long for the window at a letter a cell (``ps1_text.SEL_TIGHT``) is drawn whole at a 7 px letter pitch across
  spare cells of the same rows;
- the small "Name :" / "Place :" art of the same screen (``NAME_PLACE``) as «Ім'я :» / «Місце :», from
  ``labels/name_place.png`` (hand-set pixels in the stock levels, the two colons on their stock texels);
- the gothic letter cells (``GOTHIC_PAGE``, both hashes 0: the port writes them from its gothic word hook);
- the two HUD plates in both their VRAM copies (``hud_plates``), hashed against a gameplay dump;
- the prologue banner ``Final Stage : "Bloodlines"`` (``BANNER``: texture page 17, a 16-level anti-aliased
  ramp) as «Останній етап : "Кровні узи"», rendered by ``banner`` from the italic chancery face the stock
  banner is set in (Monotype Corsiva) and hashed against the gameplay dump;
- the zone name banners (``ZONE_NAMES``) and the elevator notice (``ZONE_NOTES``). A stage keeps its name as a
  compressed 128 x 128 graphic that its graphics bank loads to the same texture page 17: a 240-texel strip cut
  in two, texels 0..119 on rows 0..39 at u 0, texels 120..239 on rows 64..103 at u 8. ``zone_page`` renders the
  Ukrainian name in the same face into ``labels/zone_<code>.png``; the stock rows for the hashes are unpacked
  from the game image (``decompress``), so these records are built only when the image is given. The inverted
  castle loads no name graphic.

The stock VRAM dumps are build inputs only (the Linux test host writes them with ``SOTN_DUMP_VRAM``)::

    python -m plugins.castlevania_sotn_xbla.ps1_vram build <file select dump> <gameplay dump> <ps1vram_uk.bin> [preview dir] [--image xex_image.bin]
    python -m plugins.castlevania_sotn_xbla.ps1_vram zones <MTCORSVA.TTF> <labels dir>
    python -m plugins.castlevania_sotn_xbla.ps1_vram quantize <generated.png> <labels/name.png>
    python -m plugins.castlevania_sotn_xbla.ps1_vram gothic <generated sheet.png> <labels/gothic.png>
    python -m plugins.castlevania_sotn_xbla.ps1_vram banner <MTCORSVA.TTF> <labels/bloodlines.png>
"""
from __future__ import annotations

import os
import struct
import sys
from typing import Dict, List, Tuple

from plugins.castlevania_sotn_xbla import hud_plates, ps1_text

MAGIC = b"SOTNPS1V"
VRAM_W, VRAM_H = 1024, 512
LABELS: Dict[str, Tuple[int, int]] = {"copy": (768, 128), "delete": (768, 160), "entry": (768, 192),
                                      "change": (768, 224), "select": (800, 144)}
LABEL_W, LABEL_H = 32, 32  # halfwords x rows: 128 x 32 texels
# The labels' CLUT (VRAM 304,240) as RGB; 13..15 are reds no label uses.
PALETTE = [(0, 0, 0), (24, 24, 24), (88, 88, 88), (168, 168, 168), (248, 248, 248), (248, 248, 248), (0, 16, 80),
           (32, 48, 112), (96, 112, 176), (112, 56, 0), (160, 120, 0), (248, 208, 24), (248, 248, 128),
           (80, 0, 0), (128, 0, 0), (176, 0, 0)]
OUTLINE, INK_MAX = 1, 12
# The gothic words of the screen (select your destiny, new game, used, no data, no card) are 16 x 16 cells of
# texture page 12 (A..Z at u 128, v 176, 8 a row; nibbles 5 fill, 4 light edge, 3 dark edge, 2 a ring round the
# ink). The Ukrainian letters with no Latin look-alike are drawn in ``labels/gothic.png`` (128 x 32, index =
# nibble, 8 cells a row in GOTHIC_DRAWN order) and written over the empty page GOTHIC_PAGE; the port's letter
# table (``ps1_code.gothic_table``) points at them. One constant: the port still confirms the page in play.
GOTHIC_PAGE = 29  # VRAM 832,256
GOTHIC_X, GOTHIC_Y = (GOTHIC_PAGE & 15) * 64, (GOTHIC_PAGE >> 4) * 256
GOTHIC_DRAWN = "БГДЖЗИЙЛПЬЮЯ"
GOTHIC_LEVELS, GOTHIC_RING, GOTHIC_INK = (0, 2, 3, 4, 5), 2, 3  # a nibble >= GOTHIC_INK is ink
CELL, GEN_INK = 16, 100  # a generated pixel below GEN_INK (the dark outline) is background
SHEET_X, SHEET_COPIES = 896, (0, 256)
SEL_FIRST_ROW, SEL_ROWS = 6, 5  # cell rows 6..10 of the sheet: codes 0x60..0xAF (71 Ukrainian cells)
SHEET_INK = 6
# The prologue banner: halfword x, row y, halfwords wide, rows (texture page 17 = VRAM 64,256; u 16..111, v 1..30).
BANNER = (68, 257, 24, 30)
BANNER_LINES = (("Останній етап :", 14), ('"Кровні узи"', 17))  # text, point size: both fill the stock width
# Zone name banners: zone code -> (address of the stage's compressed name graphic, the Ukrainian name).
ZONE_X, ZONE_Y, ZONE_W, ZONE_ROWS = 64, 256, 32, 128  # texture page 17: halfword x, row y, halfwords, rows
ZONE_NAMES: Dict[str, Tuple[int, str]] = {
    "NO0": (0x82BB0B00, "Мармурова галерея"), "NO1": (0x82BB0808, "Зовнішній мур"),
    "LIB": (0x82BB0F70, "Довга бібліотека"), "CAT": (0x82BB1EF0, "Катакомби"),
    "NO2": (0x82BB03D8, "Покої Олрокса"), "CHI": (0x82BB1A48, "Покинута копальня"),
    "DAI": (0x82BB1670, "Королівська каплиця"), "NO4": (0x82BAFE40, "Підземні печери"),
    "ARE": (0x82BB21D8, "Колізей"), "TOP": (0x82BAF268, "Головна вежа"),
    "NZ0": (0x82BAF8A8, "Алхімічна лабораторія"), "NZ1": (0x82BAF588, "Годинникова вежа"),
    "DRE": (0x82BB12F8, "Жахіття"),
}
ZONE_NOTES: Dict[str, Tuple[int, str]] = {"NO1_elevator": (0x82BAEEE0, "Ліфт увімкнено.")}  # one 128-texel line
STRIP_W, STRIP_ROWS, STRIP_CUT, STRIP_U, STRIP_V = 240, 40, 120, 8, 64
STRIP_INK = 224  # the widest stock name (Underground Caverns)
ZONE_FACE = (26, 27)  # point size, baseline row: capitals on rows 9..26 as in the stock names
NOTE_FACE = (17, 15)  # the stock notice keeps rows 1..20
IMAGE_BASE = 0x82000000
# The file select's small "Name :" / "Place :" art (halfword x, row y, halfwords wide, rows), the colons kept.
NAME_PLACE = (800, 240, 20, 13)
LABELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labels")
# The 8-row cells of the marked letters (the 11-row latin1 cells keep the marks above the body).
SEL_DRAWN = {
    "Й": ["..#..#..", "...##...", ".#....#.", ".#...##.", ".#.##.#.", ".##...#.", ".#....#.", "........"],
    "Ї": ["..#..#..", "...###..", "....#...", "....#...", "....#...", "....#...", "...###..", "........"],
}


def fnv(data: bytes, h: int = 2166136261) -> int:
    for c in data:
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h


def stock_rows(vram: bytes, x: int, y: int, w: int, h: int) -> List[bytes]:
    return [vram[((y + r) * VRAM_W + x) * 2:((y + r) * VRAM_W + x + w) * 2] for r in range(h)]


def texels(rows: List[bytes]) -> List[List[int]]:
    """Nibbles of big-endian halfword rows, left texel first."""
    out = []
    for row in rows:
        t = []
        for i in range(0, len(row), 2):
            v = (row[i] << 8) | row[i + 1]
            t += [(v >> (4 * k)) & 15 for k in range(4)]
        out.append(t)
    return out


def pack(nibbles: List[List[int]]) -> bytes:
    out = bytearray()
    for row in nibbles:
        for i in range(0, len(row), 4):
            out += struct.pack(">H", row[i] | row[i + 1] << 4 | row[i + 2] << 8 | row[i + 3] << 12)
    return bytes(out)


def quantize(image):
    """A generated label (any size, black outside the art) as the 128 x 32 palette-indexed picture: every texel
    takes the nearest CLUT colour, a one-texel dark outline rings the art, the rest is transparent (index 0)."""
    from PIL import Image

    rgb = image.convert("RGB").resize((LABEL_W * 4, LABEL_H), Image.LANCZOS)
    w, h = rgb.size
    ink = [[max(rgb.getpixel((x, y))) > 48 for x in range(w)] for y in range(h)]
    out = Image.new("P", (w, h))
    out.putpalette(sum((list(c) for c in PALETTE), []) + [0] * (768 - 48))
    for y in range(h):
        for x in range(w):
            if ink[y][x]:
                r, g, b = rgb.getpixel((x, y))
                out.putpixel((x, y), min(range(1, INK_MAX + 1),
                                         key=lambda n: sum((a - b_) ** 2 for a, b_ in zip(PALETTE[n], (r, g, b)))))
            elif any(ink[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                     if 0 <= x + dx < w and 0 <= y + dy < h):
                out.putpixel((x, y), OUTLINE)
    return out


def label_nibbles(path: str, w: int = LABEL_W, h: int = LABEL_H) -> List[List[int]]:
    from PIL import Image

    with Image.open(path) as im:
        if im.mode != "P" or im.size != (w * 4, h):
            raise ValueError(f"{path}: not a {w * 4}x{h} palette-indexed label")
        return [[im.getpixel((x, y)) for x in range(w * 4)] for y in range(h)]


def banner(font_path: str, lines=BANNER_LINES, scale: int = 8):
    """The banner as a palette image (index = nibble = brightness): each line drawn at ``scale`` times its size
    with a thin stroke, box-filtered down, centred; the first line at the top row + 1, the last on the bottom."""
    from PIL import Image, ImageDraw, ImageFont

    w, h = BANNER[2] * 4, BANNER[3]
    grey = Image.new("L", (w, h))
    for k, (text, size) in enumerate(lines):
        big = Image.new("L", (w * scale * 2, h * scale))
        ImageDraw.Draw(big).text((scale * 10, scale * 2), text, font=ImageFont.truetype(font_path, size * scale),
                                 fill=255, stroke_width=scale * 3 // 10, stroke_fill=255)
        ink = big.crop(big.getbbox())
        lw, lh = -(-ink.width // scale), -(-ink.height // scale)
        if lw > w - 4:
            raise ValueError(f"banner: {text!r} is {lw} texels wide, the rectangle holds {w - 4}")
        cell = Image.new("L", (lw * scale, lh * scale))
        cell.paste(ink, (0, 0))
        grey.paste(cell.resize((lw, lh), Image.BOX), ((w - lw) // 2, h - lh if k else 1))
    out = Image.new("P", (w, h))
    out.putpalette([v for n in range(16) for v in (n * 17,) * 3])
    out.putdata([(v * 15 + 127) // 255 for v in grey.tobytes()])
    return out


def decompress(image: bytes, address: int, texels_out: int = ZONE_W * 4 * ZONE_ROWS) -> List[int]:
    """The nibbles of a compressed stage graphic (the game's own packer): 8 dictionary bytes, then a nibble
    stream, high nibble first. Ops: 0 = a long zero run, 1/3/4 = one/two/three literals, 2 = a nibble twice,
    5 = a nibble run, 6 = a short zero run, 7..14 = a dictionary byte (0x1n one n, 0x2n two, 0x6n zeros), 15 = end."""
    at = address - IMAGE_BASE
    table, pos = image[at:at + 8], (at + 8) * 2
    out: List[int] = []

    def read() -> int:
        nonlocal pos
        byte = image[pos >> 1]
        pos += 1
        return byte & 15 if pos & 1 == 0 else byte >> 4

    while len(out) <= texels_out:
        op = read()
        if op == 0:
            n = read() * 16
            out += [0] * (n + read() + 0x13)
        elif op in (1, 3, 4):
            out += [read() for _ in range((1, 0, 2, 3)[op - 1])]
        elif op == 2:
            out += [read()] * 2
        elif op == 5:
            nibble = read()
            out += [nibble] * (read() + 3)
        elif op == 6:
            out += [0] * (read() + 3)
        elif op == 15:
            break
        else:
            byte = table[op - 7]
            kind, nibble = byte >> 4, byte & 15
            if kind not in (1, 2, 6):
                raise ValueError(f"graphic {address:08X}: dictionary byte {byte:02X}")
            out += [nibble] * kind if kind != 6 else [0] * (nibble + 3)
    if len(out) != texels_out:
        raise ValueError(f"graphic {address:08X}: {len(out)} texels, expected {texels_out}")
    return out


def _line(font_path: str, text: str, face: Tuple[int, int], width: int, ink: int, scale: int = 8):
    """One line as a ``width`` x STRIP_ROWS grey image: drawn at ``scale`` times its size with a thin stroke, the
    widest letter spacing (2 texels down to 0, then a point or two smaller) that keeps it inside ``ink`` texels,
    box-filtered down, centred."""
    from PIL import Image, ImageDraw, ImageFont

    size, baseline = face
    for track, shrink in ((2, 0), (1.5, 0), (1, 0), (0.5, 0), (0, 0), (0, 1), (0, 2)):
        font = ImageFont.truetype(font_path, (size - shrink) * scale)
        big = Image.new("L", (width * scale * 2, STRIP_ROWS * scale))
        draw, x = ImageDraw.Draw(big), scale * 10.0
        for ch in text:
            draw.text((x, baseline * scale), ch, font=font, fill=255, anchor="ls",
                      stroke_width=scale * 3 // 10, stroke_fill=255)
            x += font.getlength(ch) + track * scale
        left, _, right, _ = big.getbbox()
        lw = -(-(right - left) // scale)
        if lw <= ink:
            cell = Image.new("L", (lw * scale, STRIP_ROWS * scale))
            cell.paste(big.crop((left, 0, right, STRIP_ROWS * scale)), (0, 0))
            grey = Image.new("L", (width, STRIP_ROWS))
            grey.paste(cell.resize((lw, STRIP_ROWS), Image.BOX), ((width - lw) // 2, 0))
            return grey
    raise ValueError(f"zone name: {text!r} is {lw} texels wide, the strip holds {ink}")


def zone_page(font_path: str, text: str, note: bool = False):
    """The 128 x 128 name page as a palette image (index = nibble = brightness). A name is one 240-texel strip
    cut in two as the stage draws it; a notice is one 128-texel line with the stock one-texel dark ring."""
    from PIL import Image

    width = ZONE_W * 4
    page = Image.new("L", (width, ZONE_ROWS))
    if note:
        line = _line(font_path, text, NOTE_FACE, width, width - 4)
        px = [(v * 15 + 127) // 255 for v in line.tobytes()]
        ring = [1 if not n and any(px[i + d] for d in (-1, 1, -width, width) if 0 <= i + d < len(px)) else n
                for i, n in enumerate(px)]
        page.putdata(ring + [0] * (width * (ZONE_ROWS - STRIP_ROWS)))
    else:
        strip = _line(font_path, text, ZONE_FACE, STRIP_W, STRIP_INK)
        strip.putdata([(v * 15 + 127) // 255 for v in strip.tobytes()])
        page.paste(strip.crop((0, 0, STRIP_CUT, STRIP_ROWS)), (0, 0))
        page.paste(strip.crop((STRIP_CUT, 0, STRIP_W, STRIP_ROWS)), (STRIP_U, STRIP_V))
    out = Image.new("P", page.size)
    out.putpalette([v for n in range(16) for v in (n * 17,) * 3])
    out.putdata(page.tobytes())
    return out


def zone_records(image: bytes, labels_dir: str = LABELS_DIR) -> List[Record]:
    """One record a zone name: the rows from the first to the last inked row of either picture, the whole page
    wide, hashed against the stock graphic unpacked from the game image."""
    out: List[Record] = []
    width = ZONE_W * 4
    for code, (address, _) in {**ZONE_NAMES, **ZONE_NOTES}.items():
        flat = decompress(image, address)
        stock = [flat[r * width:(r + 1) * width] for r in range(ZONE_ROWS)]
        art = label_nibbles(os.path.join(labels_dir, f"zone_{code}.png"), ZONE_W, ZONE_ROWS)
        inked = [r for r in range(ZONE_ROWS) if any(stock[r]) or any(art[r])]
        top, rows = inked[0], inked[-1] - inked[0] + 1
        out.append((f"zone_{code}", ZONE_X, ZONE_Y + top, ZONE_W, rows, art[top:top + rows],
                    [pack([row]) for row in stock[top:top + rows]]))
    return out


def _runs(flags: List[bool], gap: int, least: int) -> List[Tuple[int, int]]:
    """[start, end) of every run of True; runs closer than ``gap`` merge (a breve over its letter), runs shorter
    than ``least`` are specks."""
    raw, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            raw.append((start, i))
            start = None
    runs: List[Tuple[int, int]] = []
    for a, b in raw:
        if b - a < least:
            continue
        if runs and a - runs[-1][1] < gap:
            runs[-1] = (runs[-1][0], b)
        else:
            runs.append((a, b))
    return runs


# A letter drawn as another letter's generated body under a hand-drawn mark (a breve squeezed by the generator
# into 13 rows comes out as a smudge): letter -> (body letter, mark rows at the cell's top).
MARKS = {"Й": ("И", ["#....#", ".####."])}


def gothic_cell(grey, box: Tuple[int, int, int, int], mark: List[str] = ()) -> List[List[int]]:
    """One generated letter (``box`` of a greyscale image) as a 16 x 16 cell at the stock levels: the ink fits
    rows 1..13 (under ``mark``, when given) and columns 1..14, stands on row 13, takes 5 / 4 / 3 by brightness,
    and a ring of 2 goes round it."""
    from PIL import Image

    letter = grey.crop(box).point(lambda v: v if v >= GEN_INK else 0)  # the generator's dark outline is no ink
    height = 13 - (len(mark) + 1 if mark else 0)
    scale = min(14 / letter.width, height / letter.height)
    letter = letter.resize((max(1, round(letter.width * scale)), max(1, round(letter.height * scale))), Image.LANCZOS)
    cell = [[0] * CELL for _ in range(CELL)]
    x0, y0 = 1 + (14 - letter.width) // 2, 14 - letter.height
    for y in range(letter.height):
        for x in range(letter.width):
            v = letter.getpixel((x, y))
            cell[y0 + y][x0 + x] = 5 if v >= 200 else 4 if v >= 120 else 3 if v >= 48 else 0
    for y, row in enumerate(mark):
        for x, p in enumerate(row):
            if p == "#":
                cell[1 + y][1 + (14 - len(row)) // 2 + x] = 5
    for y in range(CELL):
        for x in range(CELL):
            if cell[y][x] == 0 and any(0 <= y + dy < CELL and 0 <= x + dx < CELL and cell[y + dy][x + dx] >= GOTHIC_INK
                                       for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                cell[y][x] = GOTHIC_RING
    return cell


def gothic_sheet(image, letters: str = GOTHIC_DRAWN):
    """A generated letter sheet (the letters on black, in reading order, none touching) as the 128 x 32
    palette-indexed page of ``len(letters)`` cells, 8 a row; raises when the sheet holds another count. A
    ``MARKS`` letter takes its body letter's generated shape under the hand-drawn mark."""
    from PIL import Image

    grey = image.convert("L")
    w, h = grey.size
    ink = [[grey.getpixel((x, y)) >= GEN_INK for x in range(w)] for y in range(h)]
    boxes = []
    for top, bottom in _runs([any(row) for row in ink], h // 12, h // 8):
        for left, right in _runs([any(ink[y][x] for y in range(top, bottom)) for x in range(w)], w // 80, w // 60):
            rows = [y for y in range(top, bottom) if any(ink[y][left:right])]
            boxes.append((left, rows[0], right, rows[-1] + 1))
    if len(boxes) != len(letters):
        raise ValueError(f"gothic sheet: {len(boxes)} letters found, {len(letters)} expected")
    out = Image.new("P", (LABEL_W * 4, LABEL_H))
    out.putpalette(sum(([min(255, n * 48)] * 3 for n in range(16)), []))
    for k, ch in enumerate(letters):
        body, mark = MARKS.get(ch, (ch, []))
        if body in letters:
            cell = gothic_cell(grey, boxes[letters.index(body)], mark)
        else:
            raise ValueError(f"gothic sheet: {ch!r} needs the body letter {body!r}")
        for y, row in enumerate(cell):
            for x, n in enumerate(row):
                out.putpixel(((k % 8) * CELL + x, (k // 8) * CELL + y), n)
    return out


# The look-alike letters of the ``ps1_text.SEL_TIGHT`` lines, drawn like the sheet's Latin cells.
SEL_ALIKE = {
    "а": ["........", "........", "..###...", ".....#..", "..####..", ".#...#..", "..#####.", "........"],
    "е": ["........", "........", "..####..", ".#....#.", ".######.", ".#......", "..####..", "........"],
    "о": ["........", "........", "..####..", ".#....#.", ".#....#.", ".#....#.", "..####..", "........"],
    "р": ["........", "........", ".#.###..", ".##...#.", ".##...#.", ".#.###..", ".#......", ".#......"],
    "у": ["........", "........", ".#....#.", ".#....#.", ".#...##.", "..###.#.", "......#.", "..####.."],
}


def _sel_art(ch: str) -> List[List[int]]:
    """A letter's 8 x 8 cell."""
    art = [[SHEET_INK if p == "#" else 0 for p in row]
           for row in SEL_DRAWN.get(ch) or SEL_ALIKE.get(ch) or ps1_text.DRAWN[ch]]
    if len(art) != 8 or any(len(row) != 8 for row in art):
        raise ValueError(f"sheet cell {ch!r}: not 8 x 8")
    return art


def sel_cells() -> List[List[int]]:
    """The nibbles of cell rows 6..10 (40 rows of 128 texels): the drawn Ukrainian cells at their SEL codes
    (look-alikes are written with the Latin cell and stay blank), then the ``ps1_text.SEL_TIGHT`` lines, each
    drawn at its tight pitch across its spare cells."""
    rows = [[0] * 128 for _ in range(SEL_ROWS * 8)]

    def put(code: int, art: List[List[int]]) -> None:
        cell = code - SEL_FIRST_ROW * 16
        for y, row in enumerate(art):
            rows[(cell // 16) * 8 + y][(cell % 16) * 8:(cell % 16) * 8 + 8] = row

    for ch, code in ps1_text.SEL_CODE.items():
        if ch not in ps1_text.HOMOGLYPHS:
            put(code, _sel_art(ch))
    for line, (codes, xs) in ps1_text.sel_tight().items():
        strip = [[0] * (len(codes) * 8) for _ in range(8)]
        for ch, x in zip(line, xs):
            if ch != " ":
                for y, row in enumerate(_sel_art(ch)):
                    strip[y][x:x + 8] = [a or b for a, b in zip(strip[y][x:x + 8], row)]
        for k, code in enumerate(codes):
            put(code, [row[k * 8:k * 8 + 8] for row in strip])
    return rows


Record = Tuple[str, int, int, int, int, List[List[int]], List[bytes]]  # name, x, y, w, h, nibbles, stock rows


def records(vram: bytes, labels_dir: str = LABELS_DIR, hud_vram: bytes = b"", image: bytes = b"") -> List[Record]:
    """Every record with its stock rows: the file select art against ``vram`` (a file select dump), the HUD
    plates against ``hud_vram`` (a gameplay dump), the gothic page with no stock rows (the port writes it from
    the gothic word hook with both hashes 0, never by VRAM look)."""
    out: List[Record] = []
    for name, (x, y) in LABELS.items():
        out.append((name, x, y, LABEL_W, LABEL_H, label_nibbles(os.path.join(labels_dir, f"{name}.png")),
                    stock_rows(vram, x, y, LABEL_W, LABEL_H)))
    for y0 in SHEET_COPIES:
        y = y0 + SEL_FIRST_ROW * 8
        out.append((f"sheet{y0}", SHEET_X, y, 32, SEL_ROWS * 8, sel_cells(), stock_rows(vram, SHEET_X, y, 32, SEL_ROWS * 8)))
    gothic = label_nibbles(os.path.join(labels_dir, "gothic.png"))
    if any(n not in GOTHIC_LEVELS for row in gothic for n in row):
        raise ValueError("gothic.png: a nibble outside the stock levels")
    if any(gothic[y][x] >= GOTHIC_INK for y in range(LABEL_H) for x in range(LABEL_W * 4)
           if y % CELL in (0, CELL - 1) or x % CELL in (0, CELL - 1)):
        raise ValueError("gothic.png: ink on a cell border")
    out.append(("gothic", GOTHIC_X, GOTHIC_Y, LABEL_W, LABEL_H, gothic, []))
    x, y, w, h = NAME_PLACE
    out.append(("name_place", x, y, w, h, label_nibbles(os.path.join(labels_dir, "name_place.png"), w, h),
                stock_rows(vram, x, y, w, h)))
    for y in (hud_plates.RICHTER_Y, hud_plates.PAUSE_Y):
        for x in hud_plates.PAGES:
            stock = stock_rows(hud_vram or vram, x, y, hud_plates.W // 4, hud_plates.H)
            out.append((f"hud{y}_{x}", x, y, hud_plates.W // 4, hud_plates.H, hud_plates.plate(texels(stock), y), stock))
    x, y, w, h = BANNER
    art = label_nibbles(os.path.join(labels_dir, "bloodlines.png"), w, h)
    if any(row[0] or row[1] or row[-2] or row[-1] for row in art):
        raise ValueError("bloodlines.png: ink in the 2-texel side margin")
    out.append(("bloodlines", x, y, w, h, art, stock_rows(hud_vram or vram, x, y, w, h)))
    return out + (zone_records(image, labels_dir) if image else [])


def build(vram: bytes, labels_dir: str = LABELS_DIR, hud_vram: bytes = b"", image: bytes = b"") -> bytes:
    for dump in (vram, hud_vram or vram):
        if len(dump) != VRAM_W * VRAM_H * 2:
            raise ValueError(f"VRAM dump: {len(dump)} bytes, expected {VRAM_W * VRAM_H * 2}")
    out = bytearray()
    recs = records(vram, labels_dir, hud_vram, image)
    for _, x, y, w, h, nibbles, stock in recs:
        body = pack(nibbles)
        if len(body) != w * h * 2:
            raise ValueError(f"record {x},{y}: {len(body)} bytes for {w}x{h} halfwords")
        first, whole = (fnv(stock[0]), fnv(b"".join(stock))) if stock else (0, 0)
        out += struct.pack("<HHHHII", x, y, w, h, first, whole) + body
    return MAGIC + struct.pack("<II", 1, len(recs)) + bytes(out)


def parse(data: bytes) -> List[Tuple[int, int, int, int, int, int, bytes]]:
    """(x, y, w, h, first, all, body) of every record."""
    if data[:8] != MAGIC or struct.unpack_from("<I", data, 8)[0] != 1:
        raise ValueError("not a version 1 SOTNPS1V file")
    n, at, out = struct.unpack_from("<I", data, 12)[0], 16, []
    for _ in range(n):
        x, y, w, h, first, whole = struct.unpack_from("<HHHHII", data, at)
        at += 16
        out.append((x, y, w, h, first, whole, data[at:at + w * h * 2]))
        at += w * h * 2
    return out


def preview(vram: bytes, out_dir: str, labels_dir: str = LABELS_DIR, scale: int = 4, hud_vram: bytes = b"",
            image: bytes = b"") -> List[str]:
    """One PNG per record, stock and new side by side in the CLUT's colours (the sheets and plates in grey), at
    ``scale``."""
    from PIL import Image

    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for name, x, y, w, h, new, stock_ in records(vram, labels_dir, hud_vram, image):
        stock = texels(stock_) if stock_ else [[0] * (w * 4) for _ in range(h)]
        grey = not name.startswith(tuple(LABELS))
        im = Image.new("RGB", (w * 4, h * 2 + 2), (255, 0, 255))
        for k, nibbles in enumerate((stock, new)):
            for yy, row in enumerate(nibbles):
                for xx, n in enumerate(row):
                    im.putpixel((xx, k * (h + 2) + yy), (n * 17,) * 3 if grey else PALETTE[n])
        path = os.path.join(out_dir, f"{name}.png")
        im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)
        paths.append(path)
    return paths


def main(argv: List[str]) -> int:
    image = b""
    if "--image" in argv[:-1]:
        at = argv.index("--image")
        with open(argv[at + 1], "rb") as f:
            image = f.read()
        argv = argv[:at] + argv[at + 2:]
    if len(argv) in (4, 5) and argv[0] == "build":
        with open(argv[1], "rb") as f:
            vram = f.read()
        with open(argv[2], "rb") as f:
            hud_vram = f.read()
        data = build(vram, hud_vram=hud_vram, image=image)
        ps1_text._write(argv[3], data)
        print(f"{argv[3]}: {len(data)} bytes, {len(parse(data))} records")
        if len(argv) == 5:
            print("\n".join(preview(vram, argv[4], hud_vram=hud_vram, image=image)))
        return 0
    if len(argv) == 3 and argv[0] == "zones":
        for code, (_, text) in {**ZONE_NAMES, **ZONE_NOTES}.items():
            path = os.path.join(argv[2], f"zone_{code}.png")
            zone_page(argv[1], text, code in ZONE_NOTES).save(path)
            print(path)
        return 0
    if len(argv) == 3 and argv[0] == "banner":
        banner(argv[1]).save(argv[2])
        print(argv[2])
        return 0
    if len(argv) == 3 and argv[0] in ("quantize", "gothic"):
        from PIL import Image

        with Image.open(argv[1]) as im:
            (quantize if argv[0] == "quantize" else gothic_sheet)(im).save(argv[2])
        print(argv[2])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
