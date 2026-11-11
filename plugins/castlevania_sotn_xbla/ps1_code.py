"""``ps1code_uk.bin``: the Ukrainian words of the file select screen's messages, which the code names directly.

The SEL screen hands its tall-font messages to ``sub_8239AEC8`` as string addresses built into ``default.xex``, so
``ps1text_uk.bin`` has no slot to repoint. The port reads this file instead (``src/text/ps1_code_text.cpp``):
little-endian ``SOTNPS1C``, u32 version 1, u32 n, n x {u32 address of the stock string, u32 offset of the
replacement from the file start}, then the NUL-terminated replacements in the BIOS font's encoding
(``ps1_text.encode_cstr``) with this routine's traps closed:

- a quote is ``0x8168`` twice (one eats the next byte); no ASCII punctuation (a comma drew a star and ate the
  NUL): ``, . ? ! : -`` and digits are written full-width; ``Ґ`` (``0x86 0x00``) would end the string, so it is
  refused; ``’`` is the stock apostrophe ``0x8166``.
- a line holds 27 half-width cells (the longest stock line): a Shift-JIS or private glyph counts 1.5, ASCII 1.

The screen's gothic words (``select your destiny``, ``new game``, ``used``, ``no data``, ``no card``) are drawn by
``sub_8239B7A0`` from a letter table ({u8 char, u8 u, u8 v} at 0x82D591E0, a..z as 16 x 16 cells of texture page
12) and the stock words as ASCII strings. The port's hook reads two more kinds of entry from this file: the entry
keyed by the table's address is the Ukrainian letter table ({u8 char (cp1251), u8 u, u8 v, u8 page}, a zero char
ends it: look-alikes point at the stock cells, the rest at ``ps1_vram``'s drawn page), the entries keyed by a stock
word's address are the Ukrainian words in cp1251 (one byte a cell, a space a gap; a word of another length is
centred on the stock word). The name-entry grid rows (0x82211D4C..) stay stock: a name is one ASCII byte a letter.

::

    python -m plugins.castlevania_sotn_xbla.ps1_code <ps1code_uk.bin> [<stock vram dump> <gothic_words.png>]
"""
from __future__ import annotations

import os
import struct
import sys
from typing import Dict, List

from plugins.castlevania_sotn_xbla import ps1_text, ps1_vram

MAGIC = b"SOTNPS1C"
GOTHIC_TABLE = 0x82D591E0
GOTHIC_STOCK_PAGE, GOTHIC_STOCK_U, GOTHIC_STOCK_V = 12, 128, 176  # a..z, 8 a row
GOTHIC_SAME = {"А": "a", "В": "b", "Е": "e", "І": "i", "К": "k", "М": "m", "Н": "h", "О": "o", "Р": "p", "С": "c",
               "Т": "t", "Х": "x", "У": "y"}
GOTHIC_DRAWN_LETTERS = ps1_vram.GOTHIC_DRAWN
# Stock word address -> the Ukrainian word (the owner's choice of 2026-11-11; "no" and "card" are two stock words
# drawn apart, so «без носія» splits the same way).
GOTHIC_WORDS: Dict[int, str] = {
    0x82211D2C: "ОБЕРИ",     # select
    0x82211D34: "СВОЮ",      # your
    0x82211D3C: "ДОЛЮ",      # destiny
    0x82211D8C: "НОВА ГРА",  # new game
    0x82211D98: "ЗАЙНЯТО",   # used
    0x82211DA0: "ПОРОЖНЬО",  # no data
    0x82211DA8: "БЕЗ",       # no
    0x82211DAC: "НОСІЯ",     # card
}
LINE_CELLS = 27
QUOTE = b"\x81\x68" * 2
FULLWIDTH = {",": "，", ".": "．", "?": "？", "!": "！", ":": "：", "-": "－", **{d: chr(0xFF10 + int(d)) for d in "0123456789"}}

# Stock address -> Ukrainian line (the stock English in the comment). One string per drawn line.
WORDS: Dict[int, str] = {
    0x82211A6C: "－ Стерти файл －",         # － Erase File －
    0x82211A80: "－ Копіювати －",           # － Copy File －
    0x82211A90: "－ Змінити ім’я －",        # － Change Name －
    0x82211AA4: "－ Нова гра －",            # － New Game －
    0x82211D14: "Ріхтер",                   # Richter
    0x82211D1C: "Пройдено",                 # Clear
    0x82211D24: "Повтор",                   # Replay
    0x82211DC0: "Перевірка даних．",         # Checking Memory Unit.
    0x82211DD8: "Зачекайте．",               # Do not remove Memory Unit.
    0x82211DF4: "Гру не збережеш．",         # You won't be able to save
    0x82211E10: "Продовжити？",              # your game. Is that OK?
    0x82211E2C: "Оберіть файл．",            # Select file to be loaded.
    0x82211E48: "Натисніть Start，",         # Press Start button
    0x82211E5C: "щоб почати гру．",          # to begin new game.
    0x82211E70: "Оберіть \"Нова гра\"",      # Select New Game
    0x82211E80: "для нової гри．",           # to start from beginning.
    0x82211E9C: "Введіть \"RICHTER\"，",     # Input "RICHTER" to play
    0x82211EBC: "щоб бути Ріхтером．",       # as Richter Belmont.
    0x82211ED4: "Збережень",                # No data found
    0x82211EE4: "не знайдено．",             # on this Memory Unit.
    0x82211EFC: "Оберіть файл",             # Select the file
    0x82211F0C: "для зміни імені．",         # you wish to rename.
    0x82211F24: "Зміна імені．",             # Changing Name.
    0x82211F34: "Ім’я змінено．",            # Name changed.
    0x82211F44: "Помилка читання．",         # Loading error.
    0x82211F54: "Помилка запису．",          # Save error.
    0x82211F64: "Оберіть файл",             # Select file
    0x82211F70: "для копіювання．",          # to be copied.
    0x82211F80: "Куди скопіювати",          # Where do you want
    0x82211F94: "файл？",                   # to copy to?
    0x82211FA4: "Перезаписати дані？",       # OK to overwrite data?
    0x82211FBC: "Копіювання．",              # Copying data.
    0x82211FCC: "Файл скопійовано．",        # File copied.
    0x82211FDC: "для стирання．",            # to be erased.
    0x82211FEC: "Стерти цей файл？",         # Is it OK to erase file?
    0x82212008: "Файл стерто．",             # File erased.
    0x82212018: "Помилка стирання．",        # Delete error.
    0x82212028: "Читання даних．",           # Loading Memory Unit.
    0x82212040: "Помилка версії．",          # Version error.
    0x82212050: "Форматувати дані",         # Format Memory Unit
    0x82212064: "у слоті １？",              # in slot 1?
    0x822120A0: "у слоті ２？",              # in slot 2?
    0x82212074: "Відформатовано．",          # Formatting completed.
    0x8221208C: "Помилка формату．",         # Formatting error.
}


def encode(text: str) -> bytes:
    """One message line as ``sub_8239AEC8`` takes it (no NUL)."""
    if "Ґ" in text:
        raise ValueError(f"file select text: Ґ is 0x86 0x00, which ends the string: {text!r}")
    out = bytearray()
    for ch in text:
        if ch == '"':
            out += QUOTE
            continue
        ch = FULLWIDTH.get(ch, ch)
        if ord(ch) < 0x7F and not (ch.isalnum() or ch == " "):
            raise ValueError(f"file select text: ASCII punctuation {ch!r} is not safe: {text!r}")
        out += ps1_text.encode_cstr(ch)
    if 0 in out:
        raise ValueError(f"file select text: a NUL byte inside {text!r}")
    return bytes(out)


def cells(data: bytes) -> float:
    """The half-width cells a line takes: 1 per ASCII byte, 1.5 per two-byte glyph (a doubled quote draws once)."""
    data = data.replace(QUOTE, b"\x81\x68")
    i, n = 0, 0.0
    while i < len(data):
        two = data[i] >= 0x80
        n += 1.5 if two else 1
        i += 2 if two else 1
    return n


def gothic_cell_of(ch: str) -> tuple:
    """(u, v, page) of a gothic letter: the stock a..z cell of a look-alike, else its drawn cell."""
    if ch in GOTHIC_SAME:
        k = ord(GOTHIC_SAME[ch]) - 97
        return GOTHIC_STOCK_U + (k % 8) * 16, GOTHIC_STOCK_V + (k // 8) * 16, GOTHIC_STOCK_PAGE
    k = ps1_vram.GOTHIC_DRAWN.index(ch)
    return (k % 8) * 16, (k // 8) * 16, ps1_vram.GOTHIC_PAGE


def gothic_table() -> bytes:
    """The letter table entry (without its zero terminator): every look-alike, then every drawn letter."""
    return b"".join(ch.encode("cp1251") + bytes(gothic_cell_of(ch))
                    for ch in list(GOTHIC_SAME) + list(ps1_vram.GOTHIC_DRAWN))


def encode_gothic(text: str) -> bytes:
    for ch in text:
        if ch != " " and ch not in GOTHIC_SAME and ch not in ps1_vram.GOTHIC_DRAWN:
            raise ValueError(f"gothic word {text!r}: no cell for {ch!r}")
    return text.encode("cp1251")


def build(words: Dict[int, str] = WORDS, gothic: Dict[int, str] = GOTHIC_WORDS) -> bytes:
    entries = []
    for address, text in words.items():
        body = encode(text)
        if cells(body) > LINE_CELLS:
            raise ValueError(f"file select text: {text!r} takes {cells(body)} cells, the line holds {LINE_CELLS}")
        entries.append((address, body))
    if gothic:
        entries.append((GOTHIC_TABLE, gothic_table()))
        entries += [(address, encode_gothic(text)) for address, text in gothic.items()]
    recs: List[bytes] = []
    pool = bytearray()
    base = 16 + 8 * len(entries)
    for address, body in entries:
        recs.append(struct.pack("<II", address, base + len(pool)))
        pool += body + b"\0"
    return MAGIC + struct.pack("<II", 1, len(entries)) + b"".join(recs) + bytes(pool)


def parse(data: bytes) -> Dict[int, bytes]:
    """Stock address -> replacement bytes (without the NUL; the letter table up to its zero char)."""
    if data[:8] != MAGIC or struct.unpack_from("<I", data, 8)[0] != 1:
        raise ValueError("not a version 1 SOTNPS1C file")
    n = struct.unpack_from("<I", data, 12)[0]
    out = {}
    for i in range(n):
        address, offset = struct.unpack_from("<II", data, 16 + 8 * i)
        end = offset
        if address == GOTHIC_TABLE:
            while data[end]:
                end += 4
        else:
            end = data.index(b"\0", offset)
        out[address] = data[offset:end]
    return out


def gothic_preview(vram: bytes, path: str, scale: int = 4) -> None:
    """The stock words over the Ukrainian words, both drawn from their cells (stock page 12, the drawn page from
    ``labels/gothic.png``), at ``scale``."""
    from PIL import Image

    grey = {0: (40, 44, 96), 2: (24, 24, 40), 3: (104, 104, 112), 4: (176, 176, 184), 5: (248, 248, 248)}
    drawn = ps1_vram.label_nibbles(os.path.join(ps1_vram.LABELS_DIR, "gothic.png"))
    stock = {k: stock_cell(vram, GOTHIC_STOCK_U + (k % 8) * 16, GOTHIC_STOCK_V + (k // 8) * 16) for k in range(26)}
    rows = []
    for address, word in GOTHIC_WORDS.items():
        rows.append([stock[ord(c) - 97] if c != " " else None for c in STOCK_WORDS[address]])
        cells_ = []
        for ch in word:
            if ch == " ":
                cells_.append(None)
            elif ch in GOTHIC_SAME:
                cells_.append(stock[ord(GOTHIC_SAME[ch]) - 97])
            else:
                k = ps1_vram.GOTHIC_DRAWN.index(ch)
                cells_.append([row[(k % 8) * 16:(k % 8) * 16 + 16] for row in drawn[(k // 8) * 16:(k // 8) * 16 + 16]])
        rows.append(cells_)
    im = Image.new("RGB", (16 * max(len(r) for r in rows), 17 * len(rows)), grey[0])
    for j, cells_ in enumerate(rows):
        for i, cell in enumerate(cells_):
            for y in range(16):
                for x in range(16):
                    if cell:
                        im.putpixel((i * 16 + x, j * 17 + y), grey[cell[y][x]])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


STOCK_WORDS = {0x82211D2C: "select", 0x82211D34: "your", 0x82211D3C: "destiny", 0x82211D8C: "new game",
               0x82211D98: "used", 0x82211DA0: "no data", 0x82211DA8: "no", 0x82211DAC: "card"}


def stock_cell(vram: bytes, u: int, v: int) -> List[List[int]]:
    """A 16 x 16 cell of the stock page (4-bit: 4 halfwords a row) from a VRAM dump."""
    return ps1_vram.texels(ps1_vram.stock_rows(vram, (GOTHIC_STOCK_PAGE & 15) * 64 + u // 4, v, 4, 16))


def main(argv: List[str]) -> int:
    if len(argv) not in (1, 3):
        print(__doc__)
        return 2
    data = build()
    ps1_text._write(argv[0], data)
    print(f"{argv[0]}: {len(data)} bytes, {len(parse(data))} entries")
    if len(argv) == 3:
        with open(argv[1], "rb") as f:
            gothic_preview(f.read(), argv[2])
        print(argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
