"""``ps1vram_uk.bin``: the Ukrainian art of the file select screen, written over the PS1 VRAM by the recomp.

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
  look-alikes are written with the sheet's own Latin cell, so the file carries no stock pixel).

The stock VRAM dump is a build input only (the Linux test host writes it with ``SOTN_DUMP_VRAM``)::

    python -m plugins.castlevania_sotn_xbla.ps1_vram build <vram dump> <ps1vram_uk.bin> [preview dir]
    python -m plugins.castlevania_sotn_xbla.ps1_vram quantize <generated.png> <labels/name.png>
"""
from __future__ import annotations

import os
import struct
import sys
from typing import Dict, List, Tuple

from plugins.castlevania_sotn_xbla import ps1_text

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
SHEET_X, SHEET_COPIES = 896, (0, 256)
SEL_FIRST_ROW, SEL_ROWS = 6, 5  # cell rows 6..10 of the sheet: codes 0x60..0xAF (71 Ukrainian cells)
SHEET_INK = 6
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


def record(vram: bytes, x: int, y: int, w: int, h: int, nibbles: List[List[int]]) -> bytes:
    stock = stock_rows(vram, x, y, w, h)
    body = pack(nibbles)
    if len(body) != w * h * 2:
        raise ValueError(f"record {x},{y}: {len(body)} bytes for {w}x{h} halfwords")
    return struct.pack("<HHHHII", x, y, w, h, fnv(stock[0]), fnv(b"".join(stock))) + body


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


def label_nibbles(path: str) -> List[List[int]]:
    from PIL import Image

    with Image.open(path) as im:
        if im.mode != "P" or im.size != (LABEL_W * 4, LABEL_H):
            raise ValueError(f"{path}: not a {LABEL_W * 4}x{LABEL_H} palette-indexed label")
        return [[im.getpixel((x, y)) for x in range(LABEL_W * 4)] for y in range(LABEL_H)]


def sel_cells() -> List[List[int]]:
    """The nibbles of cell rows 6..10 (40 rows of 128 texels): the drawn Ukrainian cells at their SEL codes, the
    rest blank (look-alikes are written with the Latin cell; the file carries no stock pixel)."""
    rows = [[0] * 128 for _ in range(SEL_ROWS * 8)]
    for ch, code in ps1_text.SEL_CODE.items():
        if ch in ps1_text.HOMOGLYPHS:
            continue
        art = [[SHEET_INK if p == "#" else 0 for p in row] for row in SEL_DRAWN.get(ch, ps1_text.DRAWN[ch])]
        if len(art) != 8 or any(len(row) != 8 for row in art):
            raise ValueError(f"sheet cell {ch!r}: not 8 x 8")
        cell = code - SEL_FIRST_ROW * 16
        for y, row in enumerate(art):
            rows[(cell // 16) * 8 + y][(cell % 16) * 8:(cell % 16) * 8 + 8] = row
    return rows


def records(vram: bytes, labels_dir: str = LABELS_DIR) -> List[Tuple[str, int, int, int, int, List[List[int]]]]:
    out = [(name, x, y, LABEL_W, LABEL_H, label_nibbles(os.path.join(labels_dir, f"{name}.png")))
           for name, (x, y) in LABELS.items()]
    for y0 in SHEET_COPIES:
        out.append((f"sheet{y0}", SHEET_X, y0 + SEL_FIRST_ROW * 8, 32, SEL_ROWS * 8, sel_cells()))
    return out


def build(vram: bytes, labels_dir: str = LABELS_DIR) -> bytes:
    if len(vram) != VRAM_W * VRAM_H * 2:
        raise ValueError(f"VRAM dump: {len(vram)} bytes, expected {VRAM_W * VRAM_H * 2}")
    recs = records(vram, labels_dir)
    return MAGIC + struct.pack("<II", 1, len(recs)) + b"".join(record(vram, x, y, w, h, n) for _, x, y, w, h, n in recs)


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


def preview(vram: bytes, out_dir: str, labels_dir: str = LABELS_DIR, scale: int = 4) -> List[str]:
    """One PNG per record, stock and new side by side in the CLUT's colours (the sheet in grey), at ``scale``."""
    from PIL import Image

    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for name, x, y, w, h, new in records(vram, labels_dir):
        stock = texels(stock_rows(vram, x, y, w, h))
        grey = name.startswith("sheet")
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
    if len(argv) in (3, 4) and argv[0] == "build":
        with open(argv[1], "rb") as f:
            vram = f.read()
        data = build(vram)
        ps1_text._write(argv[2], data)
        print(f"{argv[2]}: {len(data)} bytes, {len(parse(data))} records")
        if len(argv) == 4:
            print("\n".join(preview(vram, argv[3])))
        return 0
    if len(argv) == 3 and argv[0] == "quantize":
        from PIL import Image

        with Image.open(argv[1]) as im:
            quantize(im).save(argv[2])
        print(argv[2])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
