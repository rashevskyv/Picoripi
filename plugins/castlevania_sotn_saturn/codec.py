"""Text codec of Castlevania: Symphony of the Night (Saturn, Dracula X Ultimate): the two string encodings.

``a`` ASCII strings (end 0x00): byte 0x01 is a new line, 0x20-0x7E are the characters.
``c`` the game's own minus-0x20 strings (end 0xFF) and ``n`` cutscene speaker names (fixed glyph count):
byte ``b`` < 0x5F is the character ``b + 0x20`` (0x00 a space), 0x0A a new line.
Ukrainian letters (``UA_CELLS``, cell ``i``) are glyph ``0x80 + i``: ``a`` byte ``0xA0 + i``, ``c``/``n``
byte ``0x80 + i`` (kana cells of the 8x8 font; a second 12x12 table the build patches into the menu code).
Any other byte is the tag ``[xNN]``.
"""
import re
from typing import List, Tuple

from plugins.castlevania_sotn_xbla.ps1_text import UA_CELLS

TAG_RE = re.compile(r"\[x[0-9A-F]{2}\]")
_TOKEN = re.compile(r"\[x[0-9A-F]{2}\]|.", re.S)
_UA_INDEX = {ch: i for i, ch in enumerate(UA_CELLS)}
# fullwidth forms (the XBLA translation's 2-byte punctuation and digits) and the ¨ quote become ASCII
_FOLD = {chr(c): chr(c - 0xFEE0) for c in range(0xFF01, 0xFF5F)}
_FOLD["¨"] = '"'
UA_BASE = {"a": 0xA0, "c": 0x80, "n": 0x80}


def decode(kind: str, raw: bytes) -> str:
    out = []
    base = UA_BASE[kind]
    for b in raw:
        if 0 <= b - base < len(UA_CELLS):
            out.append(UA_CELLS[b - base])
        elif kind == "a":
            out.append("\n" if b == 1 else chr(b) if 0x20 <= b < 0x7F else f"[x{b:02X}]")
        else:
            out.append("\n" if b == 0x0A else chr(b + 0x20) if b < 0x5F else f"[x{b:02X}]")
    return "".join(out)


def encode(kind: str, text: str) -> Tuple[bytes, List[str]]:
    """The bytes of ``text``; characters the game cannot write become '?' and are returned."""
    out, unknown = bytearray(), []
    for token in _TOKEN.findall(text.replace("\r\n", "\n")):
        if len(token) == 5 and TAG_RE.fullmatch(token):
            out.append(int(token[2:4], 16))
        elif token == "\n":
            out.append(1 if kind == "a" else 0x0A)
        elif token in _UA_INDEX:
            out.append(UA_BASE[kind] + _UA_INDEX[token])
        elif 0x20 <= ord(_FOLD.get(token, token)) < 0x7F:
            code = ord(_FOLD.get(token, token))
            out.append(code if kind == "a" else code - 0x20)
        else:
            unknown.append(token)
            out.append(ord("?") if kind == "a" else ord("?") - 0x20)
    return bytes(out), unknown


def describe(tag: str) -> str:
    if TAG_RE.fullmatch(tag):
        return f"Byte 0x{tag[2:4]} the font has no letter for (a special glyph or a control code)"
    return ""
