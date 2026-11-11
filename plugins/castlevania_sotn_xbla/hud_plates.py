"""The HUD plates of the PS1 VRAM with Ukrainian text: ``RICHTER  REST x 00`` and ``PAUSE  PUSH START``.

Both plates are 64 x 16 texels of a 4-bit sheet (nibble 9 the blue fill, 15 the text, 8/12/13 the frame) that the
game keeps twice: texture page 960,256 (halfwords 976.., rows 300.. and 324..) and page 704,256 (halfwords 720..).
``ps1_vram`` ships one record per plate and copy, hashed against a gameplay VRAM dump. The text is redrawn here
in the plates' own fonts (``FONT6``: the 6-row RICHTER capitals, ``FONT4``: the 4-row REST / PUSH START capitals;
Latin shapes copied from the stock plate, Cyrillic drawn to match): «РІХТЕР», «ЖИТТЯ» (digits and the x stay),
«ПАУЗА» over «НАТИСНИ START» (two lines: the stock line has no room for seven more letters).
"""
from __future__ import annotations

from typing import Dict, List, Tuple

BG, INK = 9, 15  # the blue fill and the text; 8 is the black frame line (rows 0 and 15, columns 1 and 62)
W, H = 64, 16
# (halfword x, row y) of each plate copy; a 4-bit plate is 16 halfwords wide.
PAGES = (976, 720)
RICHTER_Y, PAUSE_Y = 300, 324

FONT6: Dict[str, List[str]] = {
    "Р": ["###.", "#..#", "#..#", "###.", "#...", "#..."],
    "І": ["###", ".#.", ".#.", ".#.", ".#.", "###"],
    "Х": ["#..#", "#..#", ".##.", ".##.", "#..#", "#..#"],
    "Т": ["####", ".#..", ".#..", ".#..", ".#..", ".#.."],
    "Е": ["###", "#..", "###", "#..", "#..", "###"],
    "П": ["####", "#..#", "#..#", "#..#", "#..#", "#..#"],
    "А": [".##.", "#..#", "#..#", "####", "#..#", "#..#"],
    "У": ["#..#", "#..#", ".###", "...#", "...#", "###."],
    "З": ["###.", "...#", ".##.", "...#", "...#", "###."],
}
FONT4: Dict[str, List[str]] = {
    "Ж": ["#.#.#", ".###.", ".###.", "#.#.#"],
    "И": ["#..#", "#.##", "##.#", "#..#"],
    "Т": ["###", ".#.", ".#.", ".#."],
    "Я": ["####", "#..#", ".###", "#..#"],
    "Н": ["#.#", "#.#", "###", "#.#"],
    "А": ["###", "#.#", "###", "#.#"],
    "С": ["###", "#..", "#..", "###"],
    "S": ["###", "#..", "..#", "###"],
    "T": ["###", ".#.", ".#.", ".#."],
    "R": ["###", "#.#", "##.", "#.#"],
}
FONT4["A"] = FONT4["А"]
# Plate -> the text lines: (font, text, left column or None = right-aligned to ``right``, top row, right).
LINES: Dict[int, List[Tuple[Dict[str, List[str]], str, int, int]]] = {
    RICHTER_Y: [(FONT6, "РІХТЕР", 3, 7), (FONT4, "ЖИТТЯ", -58, 3)],   # a negative column: the right edge
    PAUSE_Y: [(FONT6, "ПАУЗА", 3, 2), (FONT4, "НАТИСНИ START", 6, 9)],
}
# The inner rectangle each plate's text takes (rows, columns) and is cleared to the fill first; the RICHTER
# plate keeps its x and the 00 counter (columns 39.. of rows 7..12).
CLEAR = {RICHTER_Y: ((3, 7, 2, 62), (7, 13, 2, 38)), PAUSE_Y: ((2, 14, 2, 62),)}


def width(font: Dict[str, List[str]], text: str) -> int:
    return sum(1 if ch == " " else len(font[ch][0]) + 1 for ch in text) - 1  # a space: a 2-texel gap, as stock


def draw(plate: List[List[int]], font: Dict[str, List[str]], text: str, x: int, y: int) -> None:
    if x < 0:
        x = -x - width(font, text) + 1
    for ch in text:
        if ch == " ":
            x += 1
            continue
        for r, row in enumerate(font[ch]):
            for c, p in enumerate(row):
                if p == "#":
                    plate[y + r][x + c] = INK
        x += len(font[ch][0]) + 1


def plate(stock: List[List[int]], y: int) -> List[List[int]]:
    """The stock plate's 16 rows of 64 nibbles with the Ukrainian lines in place of the English text."""
    out = [row[:] for row in stock]
    for r0, r1, c0, c1 in CLEAR[y]:
        for r in range(r0, r1):
            for c in range(c0, c1):
                out[r][c] = BG
    for font, text, x, top in LINES[y]:
        if x >= 0 and x + width(font, text) > W - 3 or x < 0 and -x - width(font, text) + 1 < 2:
            raise ValueError(f"HUD plate: {text!r} does not fit")
        draw(out, font, text, x, top)
    return out
