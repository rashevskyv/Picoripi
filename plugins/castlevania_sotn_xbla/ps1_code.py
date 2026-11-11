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

::

    python -m plugins.castlevania_sotn_xbla.ps1_code <ps1code_uk.bin>
"""
from __future__ import annotations

import struct
import sys
from typing import Dict, List

from plugins.castlevania_sotn_xbla import ps1_text

MAGIC = b"SOTNPS1C"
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


def build(words: Dict[int, str] = WORDS) -> bytes:
    recs: List[bytes] = []
    pool = bytearray()
    base = 16 + 8 * len(words)
    for address, text in words.items():
        body = encode(text)
        if cells(body) > LINE_CELLS:
            raise ValueError(f"file select text: {text!r} takes {cells(body)} cells, the line holds {LINE_CELLS}")
        recs.append(struct.pack("<II", address, base + len(pool)))
        pool += body + b"\0"
    return MAGIC + struct.pack("<II", 1, len(words)) + b"".join(recs) + bytes(pool)


def parse(data: bytes) -> Dict[int, bytes]:
    """Stock address -> replacement bytes (without the NUL)."""
    if data[:8] != MAGIC or struct.unpack_from("<I", data, 8)[0] != 1:
        raise ValueError("not a version 1 SOTNPS1C file")
    n = struct.unpack_from("<I", data, 12)[0]
    out = {}
    for i in range(n):
        address, offset = struct.unpack_from("<II", data, 16 + 8 * i)
        out[address] = data[offset:data.index(b"\0", offset)]
    return out


def main(argv: List[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    data = build()
    ps1_text._write(argv[0], data)
    print(f"{argv[0]}: {len(data)} bytes, {len(WORDS)} strings")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
