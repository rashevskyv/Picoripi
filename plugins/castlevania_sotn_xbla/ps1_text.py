"""Castlevania: Symphony of the Night (XBLA / NocturneRecomp): the PS1-side game text (layer 4) as text units.

The PS1-side text lives in the game's own image (``default.xex`` decrypted and title-updated: ``xex_image.bin``),
one static table per language. NocturneRecomp's Ukrainian slot keeps the PS1 language index at 0 (English), so
the Ukrainian text replaces the English entries at run time from ``mods/uk/game/MEDIA/ps1text_uk.bin``:
a pool of new strings plus the pointer slots to point at them (``PTR``) and in-place byte writes (``RAW``).
Scripts stay inside their own scene's data: a script read from allocated memory or from another scene's data
crashes the game at its first box, so each body goes over the scene's own IT/DE/ES/FR bodies (the document's
``free`` runs, unused while Ukrainian is on) as ``RAW`` records with a ``RAW`` write of the EN slot.
Nothing in the image is edited on disk.

Text kinds and their bytes:

- ``menu``: the 8x8 cell font (``F_GAME.bin``), one byte a cell (``A``-``Z`` = 0x21.., ``a``-``z`` = 0x41..),
  ``FF 00`` ends a string, ``01 xx`` draws cell ``xx - 0x80`` of ``latin1.bin``. Menu words, enemy names,
  tactics names.
- ``cstr``: a C string drawn through the 16x15 BIOS font: ASCII, Shift-JIS pairs, ``86 xx`` for cell ``xx``
  of the game's 16x18 Latin-1 block at 0x82E04E78, ``@`` breaks a bestiary line. Relic, item, equipment and
  spell names and descriptions, bestiary entries, the System-menu help lines.
- ``script``: a cutscene script (ASCII text, ``1A xx`` = ``latin1.bin`` cell ``xx - 0x80``, op codes), one
  text unit per dialogue box; the six-pointer language table of the scene picks the script by language.
  The interpreter (``sub_82427488``) types a plain glyph and then waits the box's speed (op ``02 n``), but it
  draws a ``1A xx`` cell and goes straight on to the next byte. A Ukrainian line written only as ``1A xx``
  cells shows at once, its box closes early and the next one waits empty for the voice. So a built script
  writes a letter with a Latin twin as the ASCII glyph (the same picture: ``latin1.bin`` cells are composed
  from that font) and follows the other Ukrainian letters with the wait op ``03 n`` of the same length
  (``encode_body``); nothing else of a box's op sequence changes.
  Cells mode (``build_patch(doc, cells=True)``, off by default): for a port build whose interpreter draws a
  byte 0x80..0xFF from its ``latin1.bin`` cell with the plain glyph's wait. Every Ukrainian letter is its one
  cell byte (twins too) and ``! , - . : ?`` are the cells 0xC7.. (``CELL_PUNCT``), so a box is set in one
  font (``dialogue_serif``, ``serif_font_cells``) at the stock pace with no added op.
- ``sel``: the hint lines of the file select / name entry screen (``Select``, ``Decide``, ...) and the dialogue
  speaker names: ``menu`` bytes, but these drawers show every byte as a cell of the 16 x 16 sheet in the PS1 VRAM
  (no ``01 xx`` escape), so the Ukrainian letters are single bytes 0x60.. (``SEL_CODE``), the kana cells
  ``ps1_vram`` redraws; a letter with a Latin twin takes the Latin cell (``HOMOGLYPHS``).

Ukrainian letters: ``menu`` and ``script`` text reaches ``latin1.bin`` cells 0x80.. (``UA_CELLS``, drawn in
the stock 8x8 style by ``cyrillic_sheet``); ``cstr`` text uses the BIOS font's own Cyrillic (Shift-JIS 0x84xx)
and eight ``86 00..07`` cells for Ґ Є Ї ґ є ї І і, written into the Latin-1 block by ``RAW`` records; both glyph
sets are redrawn for the port's 16 -> 12 px squeeze (``bios_font``).

Picoripi document (``source/ps1text.json``)::

    {"format": "sotn-xbla-ps1text", "blocks": [{"name": ..., "kind": "menu|cstr|script", "lines": [...],
                                                "slots": [[addr, ...], ...]}, ...]}

Command line::

    python -m plugins.castlevania_sotn_xbla.ps1_text unpack <xex_image.bin> <source dir>
    python -m plugins.castlevania_sotn_xbla.ps1_text build <translation json> <stock fonts.zip> <mod dir> [--cells]
"""
from __future__ import annotations

import json
import os
import re
import struct
import sys
import zipfile
from typing import Any, Dict, List, Optional, Tuple

from plugins.castlevania_sotn import script as ps1_script
from plugins.castlevania_sotn_xbla import bios_font, dialogue_serif

FORMAT = "sotn-xbla-ps1text"
BASE = 0x82000000
MAGIC = b"SOTNPS1T"

# Tables of the World release (the title-updated image). [language] arrays: EN JA IT DE ES FR.
MENU_TABLE = 0x82E00A80
MENU_COUNT = 550
RELIC_TABLE = 0x82E04CD0
RELIC_COUNT = 60
ENEMY_NAMES_PTR = 0x82DFFBB0
ENEMY_COUNT = 400
BESTIARY = 0x82D3DA80
BESTIARY_COUNT = 146
TACTICS = 0x82D3E420
TACTICS_COUNT = 29
# Item definitions (equipment, accessories, food): {name (8x8 cells), description (C string)} per entry, EN array.
ITEM_DEFS = 0x82DFAE50
ITEM_COUNT = 217
# Spell definitions: {name, description} C strings, EN array (the JA copy is 0xE0 below, FR 0xE0 above).
SPELL_DEFS = 0x82DFD718
SPELL_COUNT = 8
# Armor, helms, cloaks and accessories: a [language] -> definitions table (8 bytes a definition: menu name,
# cstr description); the EN array runs up to the FR one.
EQUIP_TABLE = 0x82E45E40
EQUIP_COUNT = 90
# The System menu help lines (cstr) per language, 8 slots each; slot 0 is the shared "?????".
SYSTEM_HELP = 0x82E0B460
SYSTEM_HELP_COUNT = 8
# The name-entry and file-select prompts (menu font, English only): Select, Decide, Cancel, Input, "Not for-",
# Yes, No, Confirm, Error, "matted" (the second line of "Not formatted").
NAME_ENTRY_LABELS = 0x82D5C5D0
NAME_ENTRY_LABELS_COUNT = 10
# The file select's area names under a save (English only): two lines a stage, 0x50 stages, one sheet cell per
# byte. A stage without a name points both lines at one empty string; five inverted areas share one "Reverse"
# with the menu words, so each of these slots is its own unit.
AREA_NAMES = 0x82D5C350
AREA_NAMES_STAGES = 0x50
# The dialogue speaker names (English only): each scene overlay keeps a pointer table of its speakers (after a
# 0x01A101A1 word), 16 tables in all, and the file select keeps one more (Alucard, Maria, Richter). One slot per
# distinct string, the first three in their first order; ``_pointer_copies`` claims the other 26 slots. The name
# drawer shows one sheet cell per byte, so the block is of the ``sel`` kind.
SPEAKER_SLOTS = (0x82D56F38, 0x82D56F3C, 0x82CF3E3C,  # Richter, Dracula, Richter (Maria's castle scene)
                 0x82CD3538, 0x82CDDE24, 0x82CD3540, 0x82D261A8,  # Alucard, Maria, Shaft, Death
                 0x82D2CC88, 0x82D2CC8C, 0x82D3E910, 0x82CDA3DC,  # Lisa, Succubus, Master Librarian, Ferryman
                 0x82CF3E34, 0x82CF3E38)  # Alucard, Maria (Maria's castle scene: its own strings)
# The name entry screen's "Delete" hint: the code names the string by address (no pointer slot), so the Ukrainian
# word is written in place, in the six cells of the stock one.
NAME_ENTRY_DELETE = (0x82211D44, "Стерти")
# The status screen's ATT/DEF labels: a [language][2] table of BIOS-font strings; the EN pair comes first.
STATUS_LABELS = 0x82D3DE60
# The status/Equip menu (sub_82248538) builds its ATT/DEF labels from cell indexes over a Shift-JIS letter list
# instead: the list ("ＡＴＤＥＦＧＩＶＲＮ" + 0x8649) and the two index strings (ATT = 0 1 1, DEF = 2 3 4), written
# in place: the list's first five slots become А Т К З Х (Shift-JIS 0x8440..), ATT = АТК, DEF = ЗАХ.
STATUS_RAW = ((0x821FF4DC, bytes.fromhex("84408453844B84488456")),
              (0x821FF4D4, bytes.fromhex("000102FF")),
              (0x821FF4CC, bytes.fromhex("030004FF")))
# The save point's "Data saved." (sub_822465E0 names the string by address; 16 bytes in place, two a Cyrillic
# letter). «Збережено．» fits with е, р, о as one-byte ASCII letters, which the routine draws with the full-width
# Latin glyphs e, p, o: those three glyphs (address, letter) take the Ukrainian letters' design, so the word is
# one face. The full «Дані збережено．» needs the port to replace the string by its address.
SAVED = (0x821FEC80, 16, "Збережено．")
SAVED_ALIKE = {"е": ("e", 0x82E07662), "р": ("p", 0x82E077AC), "о": ("o", 0x82E0778E)}


def saved_raws() -> List[Tuple[int, bytes]]:
    address, room, text = SAVED
    data = b"".join(SAVED_ALIKE[ch][0].encode() if ch in SAVED_ALIKE else ch.encode("cp932") for ch in text)
    if len(data) >= room:
        raise ValueError(f"{text!r}: {len(data)} bytes, the string has {room - 1}")
    glyphs = [(at, bios_font.pack(bios_font.bits(bios_font.DESIGN[ch]))) for ch, (_, at) in SAVED_ALIKE.items()]
    return [(address, data.ljust(room, b"\0")), *glyphs]


SCRIPT_RANGE = (0x82C00000, 0x82E00000)
LATIN1_BLOCK = bios_font.LATIN1_BLOCK  # 128 glyphs of 16x18, 36 bytes each (codes 0x8600..0x867F)

# The 8x8 cell font's characters (sotn-decomp tools/sotn_str), as in the PS1 plugin.
CELLS = (' !"#$%&\'()男+,-./' '0123456789:人手=玉?' '石ABCDEFGHIJKLMNO' 'PQRSTUVWXYZ[剣]盾_'
         '書abcdefghijklmno' 'pqrstuvwxyz炎氷雷~女')
CELL_OF = {ch: i for i, ch in reversed(list(enumerate(CELLS)))}

# latin1.bin cells 0x80.. that Ukrainian text takes (the same numbering for menu `01 xx` and script `1A xx`).
UA_CELLS = "АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ" "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя" "«»—’…"
UA_CODE = {ch: 0x80 + i for i, ch in enumerate(UA_CELLS)}
# The file select screen's own sheet: the Ukrainian letters in its kana cells (rows 6.. of 16 cells).
SEL_CODE = {ch: 0x60 + i for i, ch in enumerate(UA_CELLS)}
SEL_CHAR = {code: ch for ch, code in SEL_CODE.items()}
# Lines too long for the file select window (14 cells) at a letter a cell: ps1_vram draws each as one picture at a
# 7 px letter pitch over spare cells of the sheet, and the whole line encodes as those cells.
SEL_TIGHT = ("Галерея", "чорного мармуру")
SEL_PITCH, SEL_SPACE = 7, 5
# cstr: Ukrainian-only letters in the Latin-1 block's unused cells; the rest is Shift-JIS Cyrillic.
CSTR_PRIVATE = {ch: i for i, ch in enumerate(bios_font.PRIVATE)}
CSTR_LATIN = {"ʼ": "’"}

# A tag: op and parameter bytes; ``@u.k`` stands for a pointer to op k of box u of the same script (jump targets,
# re-pointed when the script is rebuilt). The game fills every pointer field after load: scripts are read from a
# live guest dump (``NOCTURNE_DUMP_GUEST``), the file on disk holds zeros there.
TAG_RE = re.compile(r"\{((?:[0-9A-F]{2}|@\d+\.\d+)(?: (?:[0-9A-F]{2}|@\d+\.\d+))*)\}")
# Pointer fields inside script ops: byte offset of the first one, then every 4 bytes to the end of the op.
PTR_FIELDS = {0x0C: 1, 0x0F: 1, 0x13: 1, 0x0E: 5}
# Script op codes and their parameter byte counts (the rest take none).
# Script op codes (PS1 plugin names) and their parameter byte counts; 0 = END ends a script, 1 = line break,
# 6 = close box, 14 = SWITCH (4 bytes then nibble-pointer words), 26 (0x1A) = accent escape.
SCRIPT_PARAMS = {op: sum(widths) for op, widths in ps1_script.PARAMS.items()}
SCRIPT_END, SCRIPT_LF, SCRIPT_CLOSE, SCRIPT_SWITCH = 0, 1, 6, 14
SCRIPT_SPEED, SCRIPT_WAIT = 2, 3  # ticks after each plain glyph; wait n ticks


def _tag(data: bytes, symbols: Optional[dict] = None) -> str:
    """``{XX ..}``; pointer fields whose value is in ``symbols`` ({address: "@u.k"}) show as the symbol."""
    tokens = []
    i = 0
    first = PTR_FIELDS.get(data[0]) if symbols else None
    while i < len(data):
        if first is not None and i >= first and (i - first) % 4 == 0 and i + 4 <= len(data) \
                and struct.unpack_from(">I", data, i)[0] in symbols:
            tokens.append(symbols[struct.unpack_from(">I", data, i)[0]])
            i += 4
        else:
            tokens.append(f"{data[i]:02X}")
            i += 1
    return "{" + " ".join(tokens) + "}"


def _op_offsets(unit: bytes, cells: bool = False) -> List[int]:
    """Offsets of the ops of one box (line breaks and glyphs excluded): what ``@u.k`` counts."""
    offsets, i = [], 0
    while i < len(unit):
        if unit[i] < 0x20 and unit[i] not in (SCRIPT_LF, 0x1A):
            offsets.append(i)
        i += _op_len(unit, i, cells)
    return offsets


def script_symbols(units: List[bytes], base: int) -> dict:
    """{address: "@u.k"} for every op of the script at ``base`` (one box after the other)."""
    symbols, at = {}, base
    for u, unit in enumerate(units):
        for k, off in enumerate(_op_offsets(unit)):
            symbols[at + off] = f"@{u}.{k}"
        at += len(unit)
    return symbols


# How many ``1A xx`` letters share one wait op, finest first: a script takes the first that fits its home.
PACE_GROUPS = (1, 2, 3, 4, 6, 8, 255)
CELLS_MODE = 0  # the ``group`` of cells mode: one cell byte a letter, no wait op
CELL_PUNCT = {ch: 0x80 + len(dialogue_serif.ORDER) + i for i, ch in enumerate(dialogue_serif.PUNCT)}


def encode_body(units: List[str], base: int, group: int = 1) -> bytes:
    """The script bytes of the boxes at ``base``: ``@u.k`` pointers resolved to their new addresses. Ukrainian
    letters keep the typewriter pace (the module docstring): a wait op after every ``group`` of them, or
    single cell bytes for ``CELLS_MODE``."""
    cells = group == CELLS_MODE
    pace = [None, group, []]
    parts = []
    for unit in units:
        pace[2] = []
        parts.append((*encode_unit(unit, pace), pace[2]))
    starts, at = [], 0
    for data, _, _ in parts:
        starts.append(at)
        at += len(data)
    out = bytearray()
    for data, refs, _ in parts:
        data = bytearray(data)
        for pos, u, k in refs:
            # @u.k: the stock ops
            offsets = [o for o in _op_offsets(bytes(parts[u][0]), cells) if o not in parts[u][2]]
            if k >= len(offsets):
                raise ValueError(f"script pointer @{u}.{k}: box {u} has {len(offsets)} ops")
            struct.pack_into(">I", data, pos, base + starts[u] + offsets[k])
        out += data
    return bytes(out)


def _latin1(pair: bytes) -> str:
    """An accent escape ( / ): the cp1252 character of xx, or the raw tag when xx is none."""
    try:
        return pair[1:2].decode("cp1252") if pair[1] >= 0x80 else _tag(pair)
    except UnicodeDecodeError:
        return _tag(pair)


# --- menu kind ----------------------------------------------------------------------------------------------

def decode_menu(data: bytes) -> str:
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0xFF:
            out.append(_tag(data[i:i + 2]))
            i += 2
        elif b == 0x01 and i + 1 < len(data):
            out.append(_latin1(data[i:i + 2]))
            i += 2
        elif b < len(CELLS):
            out.append(CELLS[b])
            i += 1
        else:
            out.append(_tag(data[i:i + 1]))
            i += 1
    return "".join(out)


def encode_menu(text: str) -> bytes:
    out = bytearray()
    for i, part in enumerate(TAG_RE.split(text)):
        if i % 2:  # a {XX ..} tag
            out += bytes.fromhex(part)
            continue
        for ch in part:
            if ch in UA_CODE:
                out += bytes([0x01, UA_CODE[ch]])
            elif ch in CELL_OF:
                out.append(CELL_OF[ch])
            elif 0x80 <= ord(ch) <= 0xFF or ch in "€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ":
                out += bytes([0x01, ch.encode("cp1252")[0]])
            else:
                raise ValueError(f"menu text: no cell for {ch!r}")
    return bytes(out)


# --- sel kind -----------------------------------------------------------------------------------------------

def decode_sel(data: bytes) -> str:
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0xFF:
            out.append(_tag(data[i:i + 2]))
            i += 2
            continue
        out.append(SEL_CHAR[b] if b in SEL_CHAR else CELLS[b] if b < len(CELLS) else _tag(data[i:i + 1]))
        i += 1
    return "".join(out)


def sel_tight() -> Dict[str, Tuple[List[int], List[int]]]:
    """Each ``SEL_TIGHT`` line: its cell codes and the x of every character. The spare cells are the sheet's
    codes after the alphabet, then the look-alikes' unused ones from the last."""
    spare = [0x60 + i for i in range(len(UA_CELLS), 80)]
    spare += [SEL_CODE[ch] for ch in reversed(UA_CELLS) if ch in HOMOGLYPHS]
    out = {}
    for line in SEL_TIGHT:
        xs = [0]
        for ch in line:
            xs.append(xs[-1] + (SEL_SPACE if ch == " " else SEL_PITCH))
        cells = (xs[-1] + 8) // 8  # the last letter's ink ends one column after its pitch
        out[line], spare = (spare[:cells], xs[:-1]), spare[cells:]
    return out


def encode_sel(text: str) -> bytes:
    if text in SEL_TIGHT:
        return bytes(sel_tight()[text][0])
    out = bytearray()
    for i, part in enumerate(TAG_RE.split(text)):
        if i % 2:  # a {XX ..} tag
            out += bytes.fromhex(part)
            continue
        for ch in part:
            ch = HOMOGLYPHS.get(ch, ch)  # look-alikes take the sheet's own Latin cell (the file ships no stock art)
            if ch in SEL_CODE:
                out.append(SEL_CODE[ch])
            elif ch in CELL_OF:
                out.append(CELL_OF[ch])
            else:
                raise ValueError(f"file select text: no cell for {ch!r}")
    return bytes(out)


# --- cstr kind ----------------------------------------------------------------------------------------------

def decode_cstr(data: bytes) -> str:
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0x86 and i + 1 < len(data):
            out.append(bytes([data[i + 1] + 0x80]).decode("cp1252", "replace") if data[i + 1] >= 0x20
                       else _tag(data[i:i + 2]))
            i += 2
        elif (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC) and i + 1 < len(data):
            try:
                out.append(data[i:i + 2].decode("cp932"))
            except UnicodeDecodeError:
                out.append(_tag(data[i:i + 2]))
            i += 2
        elif 0x20 <= b < 0x7F:
            out.append(chr(b))
            i += 1
        else:
            out.append(_tag(data[i:i + 1]))
            i += 1
    return "".join(out)


def encode_cstr(text: str) -> bytes:
    out = bytearray()
    for i, part in enumerate(TAG_RE.split(text)):
        if i % 2:  # a {XX ..} tag
            out += bytes.fromhex(part)
            continue
        for ch in part:
            ch = CSTR_LATIN.get(ch, ch)
            if ch in CSTR_PRIVATE:
                out += bytes([0x86, CSTR_PRIVATE[ch]])
            elif ord(ch) < 0x7F:
                out.append(ord(ch))
            else:
                try:
                    out += ch.encode("cp932")  # the BIOS font's own Shift-JIS glyphs (incl. Cyrillic 0x84xx)
                except UnicodeEncodeError:
                    if 0xA0 <= ord(ch) <= 0xFF:
                        out += bytes([0x86, ord(ch) - 0x80])  # the Latin-1 block
                    else:
                        raise ValueError(f"cstr text: no glyph for {ch!r}") from None
    return bytes(out)


# --- script kind --------------------------------------------------------------------------------------------

def _is_pointer(raw: bytes) -> bool:
    """A guest pointer inside a script (the game fills them after load; the file on disk holds zeros)."""
    return raw[0] in (0x82, 0x83) or raw == b"\0\0\0\0"


def _op_len(data: bytes, i: int, cells: bool = False) -> int:
    """Bytes of the op (or character) at i: ASCII 1, `1A xx` and Shift-JIS pairs 2, ops 1 + parameters.
    ``cells``: a body of cells mode, where a byte 0x80.. is one cell."""
    b = data[i]
    if 0x20 <= b < 0x7F or (cells and b >= 0x80):
        return 1
    if b >= 0x80 or b == 0x1A:
        return 2
    if b == SCRIPT_SWITCH:
        j = i + 5
        while j + 4 <= len(data) and _is_pointer(data[j:j + 4]):
            j += 4
        return j - i
    return 1 + SCRIPT_PARAMS.get(b, 0)


def script_end(data: bytes) -> Optional[int]:
    """Length of the script: up to and including its first END op."""
    i = 0
    while i < len(data):
        if data[i] == SCRIPT_END:
            return i + 1
        i += _op_len(data, i)
    return None


def split_script(data: bytes) -> List[bytes]:
    """One unit per dialogue box: the bytes up to and including each close-box op."""
    units, start, i = [], 0, 0
    while i < len(data):
        n = _op_len(data, i)
        if data[i] == SCRIPT_CLOSE:
            units.append(data[start:i + n])
            start = i + n
        i += n
    if start < len(data):
        units.append(data[start:])
    return units


def decode_script(data: bytes, symbols: Optional[dict] = None) -> str:
    out = []
    i = 0
    while i < len(data):
        b = data[i]
        n = _op_len(data, i)
        chunk = data[i:i + n]
        if 0x20 <= b < 0x7F:
            out.append(chr(b))
        elif b == 0x1A:
            out.append(_latin1(chunk))
        elif b >= 0x80:
            try:
                out.append(chunk.decode("cp932"))
            except UnicodeDecodeError:
                out.append(_tag(chunk, symbols))
        elif b == SCRIPT_LF:
            out.append("\n")
        else:
            out.append(_tag(chunk, symbols))
        i += n
    return "".join(out)


def encode_script(text: str) -> bytes:
    return encode_unit(text)[0]


def encode_unit(text: str, pace: Optional[list] = None) -> Tuple[bytes, List[Tuple[int, int, int]]]:
    """The bytes of one box and its ``@u.k`` pointer fields as (offset, u, k) (written as zeros). ``pace`` =
    [the speed of the last ``02 n`` op or None, letters a wait, offsets of the added waits] carries the
    typewriter pace from box to box:
    with it a Ukrainian letter with a Latin twin is the ASCII glyph, and every ``pace[1]`` other Ukrainian
    letters (fewer before an op) are followed by ``03 n`` with their summed speed. Without it (or before any speed op) the
    letters are bare ``1A xx`` cells."""
    out = bytearray()
    refs = []
    owed = 0  # ticks of the 1A letters written since the last wait

    def settle() -> None:
        nonlocal owed
        if owed:
            pace[2].append(len(out))
            out.extend((SCRIPT_WAIT, owed))
            owed = 0

    for i, part in enumerate(TAG_RE.split(text)):
        if i % 2:  # a {XX ..} tag
            settle()
            tokens = part.split()
            if pace is not None and tokens[0] == f"{SCRIPT_SPEED:02X}":
                pace[0] = int(tokens[1], 16)
            for token in part.split():
                if token.startswith("@"):
                    u, k = token[1:].split(".")
                    refs.append((len(out), int(u), int(k)))
                    out += b"\0\0\0\0"
                else:
                    out.append(int(token, 16))
            continue
        for ch in part:
            if pace is not None and pace[1] == CELLS_MODE:
                if ch == "\n":
                    out.append(SCRIPT_LF)
                elif ch in UA_CODE or ch in CELL_PUNCT:
                    out.append(UA_CODE.get(ch) or CELL_PUNCT[ch])
                elif 0x20 <= ord(ch) < 0x7F:
                    out.append(ord(ch))
                else:  # a two-byte glyph would read as two cells
                    raise ValueError(f"script text (cells mode): no cell for {ch!r}")
                continue
            if pace is not None and pace[0] is not None and ch in UA_CODE:
                if ch in HOMOGLYPHS:
                    ch = HOMOGLYPHS[ch]
                else:
                    if owed + pace[0] > 255 or owed >= pace[0] * pace[1]:
                        settle()
                    out += bytes([0x1A, UA_CODE[ch]])
                    owed += pace[0]
                    if owed >= pace[0] * pace[1]:
                        settle()
                    continue
            if ch == "\n":
                out.append(SCRIPT_LF)
            elif ch in UA_CODE:
                out += bytes([0x1A, UA_CODE[ch]])
            elif 0x20 <= ord(ch) < 0x7F:
                out.append(ord(ch))
            elif 0x80 <= ord(ch) <= 0xFF or ch in "€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ":
                out += bytes([0x1A, ch.encode("cp1252")[0]])
            else:
                try:
                    out += ch.encode("cp932")
                except UnicodeEncodeError:
                    raise ValueError(f"script text: no glyph for {ch!r}") from None
    settle()
    return bytes(out), refs


CODECS = {"menu": (decode_menu, encode_menu), "cstr": (decode_cstr, encode_cstr),
          "script": (decode_script, encode_script), "sel": (decode_sel, encode_sel)}
CELL_KINDS = ("menu", "sel")  # one byte a cell, FF 00 ends the string


# --- the image ----------------------------------------------------------------------------------------------

class Image:
    def __init__(self, data: bytes):
        self.data = data

    def u32(self, address: int) -> int:
        return struct.unpack_from(">I", self.data, address - BASE)[0]

    def menu_string(self, address: int) -> bytes:
        o = address - BASE
        end = self.data.find(b"\xff\x00", o)
        return self.data[o:end]

    def cstring(self, address: int) -> bytes:
        o = address - BASE
        return self.data[o:self.data.find(b"\0", o)]

    def pointer_array(self, address: int, count: int) -> List[int]:
        return [self.u32(address + 4 * i) for i in range(count)]


def _pointer_block(image: Image, name: str, kind: str, slots: List[int]) -> dict:
    read = image.menu_string if kind in CELL_KINDS else image.cstring
    decode = CODECS[kind][0]
    lines = []
    for slot in slots:
        raw = read(image.u32(slot))
        text = decode(raw)
        assert CODECS[kind][1](text) == raw, f"{name}: {raw!r} does not round-trip ({text!r})"
        lines.append(text)
    return {"name": name, "kind": kind, "lines": lines, "slots": [[slot] for slot in slots]}


def _language_blocks(image: Image, name: str, kind: str, table: int, count: int) -> dict:
    """A [language] -> pointer array table: the EN block plus the other languages as context."""
    arrays = image.pointer_array(table, 6)
    block = _pointer_block(image, name, kind, [arrays[0] + 4 * i for i in range(count)])
    read = image.menu_string if kind == "menu" else image.cstring
    for lang, index in (("ja", 1), ("it", 2), ("de", 3), ("es", 4), ("fr", 5)):
        if arrays[index] != arrays[0]:
            block[lang] = [CODECS[kind][0](read(image.u32(arrays[index] + 4 * i))) for i in range(count)]
    return block


def _definition_blocks(image: Image) -> List[dict]:
    """Item names and descriptions (entries that point at the empty string are unused) and the spells."""
    names, descs = [], []
    for i in range(ITEM_COUNT):
        slot = ITEM_DEFS + 8 * i
        if image.menu_string(image.u32(slot)):
            names.append(slot)
        if image.cstring(image.u32(slot + 4)):
            descs.append(slot + 4)
    return [_pointer_block(image, "item names", "menu", names),
            _pointer_block(image, "item descriptions", "cstr", descs),
            _pointer_block(image, "spell names", "cstr", [SPELL_DEFS + 8 * i for i in range(SPELL_COUNT)]),
            _pointer_block(image, "spell descriptions", "cstr", [SPELL_DEFS + 4 + 8 * i for i in range(SPELL_COUNT)])]


def _equip_blocks(image: Image) -> List[dict]:
    """The armor/helm/cloak/accessory definitions: EN names and descriptions, the other languages as context."""
    arrays = image.pointer_array(EQUIP_TABLE, 6)
    names = _pointer_block(image, "equip names", "menu", [arrays[0] + 8 * i for i in range(EQUIP_COUNT)])
    descs = _pointer_block(image, "equip descriptions", "cstr", [arrays[0] + 4 + 8 * i for i in range(EQUIP_COUNT)])
    for lang, index in (("ja", 1), ("it", 2), ("de", 3), ("es", 4), ("fr", 5)):
        names[lang] = [decode_menu(image.menu_string(image.u32(arrays[index] + 8 * i))) for i in range(EQUIP_COUNT)]
        descs[lang] = [decode_cstr(image.cstring(image.u32(arrays[index] + 4 + 8 * i))) for i in range(EQUIP_COUNT)]
    return [names, descs]


def _name_entry_block(image: Image) -> dict:
    return _pointer_block(image, "name entry labels", "sel",
                          [NAME_ENTRY_LABELS + 4 * i for i in range(NAME_ENTRY_LABELS_COUNT)])


def _area_names_block(image: Image) -> dict:
    slots = [AREA_NAMES + 4 * i for i in range(AREA_NAMES_STAGES * 2)]
    return _pointer_block(image, "area names", "sel", [s for s in slots if image.menu_string(image.u32(s))])


def _system_help_block(image: Image) -> dict:
    block = _pointer_block(image, "system help", "cstr", [SYSTEM_HELP + 4 * i for i in range(1, SYSTEM_HELP_COUNT)])
    for lang, index in (("fr", 1), ("es", 2), ("it", 3), ("de", 4)):
        block[lang] = [decode_cstr(image.cstring(image.u32(SYSTEM_HELP + 32 * index + 4 * i)))
                       for i in range(1, SYSTEM_HELP_COUNT)]
    return block


def _script_tables(image: Image) -> List[Tuple[int, Tuple[int, ...], int]]:
    """The six-pointer (EN JA IT DE ES FR) language tables of the cutscene scripts, with the EN script length:
    six image pointers, at least five distinct, whose EN target parses to an END with some English words."""
    data = image.data
    lo, hi = SCRIPT_RANGE
    found = []
    o = 0
    while o + 24 <= len(data):
        v = struct.unpack_from(">6I", data, o)
        if all(lo <= x < hi for x in v) and len(set(v)) >= 5 and v[1] != v[0]                 and (not found or BASE + o >= found[-1][0] + 24):
            n = script_end(data[v[0] - BASE:v[0] - BASE + 0x2000])
            if n and len(re.findall(rb"[A-Za-z]{2,}[ .,!?']", data[v[0] - BASE:v[0] - BASE + n])) >= 3:
                found.append((BASE + o, v, n))
        o += 4
    return found


def _script_blocks(image: Image) -> List[dict]:
    blocks = []
    for table, v, size in _script_tables(image):
        block = {"name": f"script {table:08X}", "kind": "script", "table": table, "lines": [], "slots": [],
                 "size": size}
        for lang, index in (("en", 0), ("ja", 1), ("it", 2), ("de", 3), ("es", 4), ("fr", 5)):
            start = v[index] - BASE
            n = script_end(image.data[start:start + 0x2000]) or 0
            body = image.data[start:start + n]
            block.setdefault("bodies", []).append([v[index], n])
            raw = split_script(body)
            units = [decode_script(u, script_symbols(raw, v[index])) for u in raw]
            if lang == "en":
                assert encode_body(units, v[index]) == body, f"script {table:08X} does not round-trip"
                block["lines"] = units
                block["slots"] = [[] for _ in units]
            else:
                block[lang] = units
        blocks.append(block)
    return blocks


def free_runs(image: Image, blocks: List[dict]) -> List[List[int]]:
    """[start, end) image spans free while Ukrainian is active: the IT/DE/ES/FR script bodies, merged where only
    zero padding lies between two of them."""
    spans = sorted((a, a + n) for b in blocks if b["kind"] == "script" for a, n in b["bodies"][2:])
    runs: List[List[int]] = []
    for a, end in spans:
        if runs and a >= runs[-1][1] and not any(image.data[runs[-1][1] - BASE:a - BASE]):
            runs[-1][1] = max(runs[-1][1], end)
        else:
            runs.append([a, end])
    return runs


def unpack(image_path: str) -> dict:
    with open(image_path, "rb") as f:
        image = Image(f.read())
    scripts = _script_blocks(image)
    blocks = [
        _language_blocks(image, "menu words", "menu", MENU_TABLE, MENU_COUNT),
        _language_blocks(image, "relics", "cstr", RELIC_TABLE, RELIC_COUNT),
        _pointer_block(image, "enemy names", "menu", [image.u32(ENEMY_NAMES_PTR) + 4 * i for i in range(ENEMY_COUNT)]),
        _pointer_block(image, "bestiary", "cstr", [BESTIARY + 4 * i for i in range(BESTIARY_COUNT)]),
        _pointer_block(image, "tactics", "menu", [TACTICS + 4 * i for i in range(TACTICS_COUNT)]),
        *_definition_blocks(image),
        *_equip_blocks(image),
        _system_help_block(image), _name_entry_block(image), _area_names_block(image),
        _pointer_block(image, "speaker names", "sel", list(SPEAKER_SLOTS)),
        _pointer_block(image, "status labels", "cstr", [STATUS_LABELS, STATUS_LABELS + 4]),
        *scripts,
    ]
    free = free_runs(image, scripts)
    _pointer_copies(image, blocks, free)
    return {"format": FORMAT, "free": free, "blocks": blocks}


# The data segment: every pointer table the game keeps lies above it (the lowest is a script table at 0x82CD15B8).
DATA_SEGMENT = 0x82C00000


def _pointer_copies(image: Image, blocks: List[dict], free: List[List[int]]) -> None:
    """The status, equip, familiar and System screens keep their own pointer tables of the menu-word strings
    (0x82E00030, 0x82E403C8, 0x82E4045C, ...): every data-segment u32 that holds the address of a non-empty
    string of a block, and is no slot yet, becomes a slot of that string's first unit so the pool pointer patch
    moves the copy too. Words inside the free runs (dead script bodies the build writes over) are skipped."""
    claimed = {slot for b in blocks for slots in b["slots"] for slot in slots}
    dead = [range(a, end) for a, end in free]
    first: dict = {}
    for b in blocks:
        if b["kind"] != "script":
            for line, slots in zip(b["lines"], b["slots"]):
                if line:
                    first.setdefault(image.u32(slots[0]), slots)
    start = DATA_SEGMENT - BASE
    for i, (v,) in enumerate(struct.iter_unpack(">I", image.data[start:len(image.data) & ~3])):
        slots = first.get(v)
        address = BASE + start + 4 * i
        if slots is not None and address not in claimed and not any(address in r for r in dead):
            slots.append(address)


# --- the Cyrillic 8x8 cells (latin1.bin) -------------------------------------------------------------------

# Hand-drawn in the stock F_GAME style: 8 rows of 8; capitals on rows 0-6, lowercase x-height on rows 2-6,
# row 7 for descenders. Letters that are a Latin glyph (А=A, а=a, ...) are copied from F_GAME at build time.
HOMOGLYPHS = {"А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
              "Т": "T", "Х": "X", "І": "I", "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y",
              "х": "x", "і": "i"}
DRAWN = {
    "Б": [".######.", ".#......", ".#......", ".#####..", ".#....#.", ".#....#.", ".#####..", "........"],
    "Г": [".######.", ".#......", ".#......", ".#......", ".#......", ".#......", ".#......", "........"],
    "Ґ": ["......#.", ".######.", ".#......", ".#......", ".#......", ".#......", ".#......", "........"],
    "Д": ["..####..", "..#..#..", "..#..#..", "..#..#..", "..#..#..", ".######.", ".#....#.", ".#....#."],
    "Є": ["...###..", "..#...#.", ".#......", ".####...", ".#......", "..#...#.", "...###..", "........"],
    "Ж": ["#..#..#.", "#..#..#.", ".#.#.#..", "..###...", ".#.#.#..", "#..#..#.", "#..#..#.", "........"],
    "З": ["..####..", ".#....#.", "......#.", "...###..", "......#.", ".#....#.", "..####..", "........"],
    "И": [".#....#.", ".#...##.", ".#..#.#.", ".#.#..#.", ".##...#.", ".#....#.", ".#....#.", "........"],
    "Ї": ["...###..", "....#...", "....#...", "....#...", "....#...", "....#...", "...###..", "........"],
    "Й": [".#....#.", ".#...##.", ".#..#.#.", ".#.#..#.", ".##...#.", ".#....#.", ".#....#.", "........"],
    "Л": ["..#####.", "..#...#.", "..#...#.", "..#...#.", "..#...#.", ".##...#.", ".#....#.", "........"],
    "П": [".######.", ".#....#.", ".#....#.", ".#....#.", ".#....#.", ".#....#.", ".#....#.", "........"],
    "У": [".#....#.", ".#....#.", ".#....#.", "..#####.", "......#.", ".#....#.", "..####..", "........"],
    "Ф": ["...##...", "..####..", ".#.##.#.", ".#.##.#.", ".#.##.#.", "..####..", "...##...", "........"],
    "Ц": [".#...#..", ".#...#..", ".#...#..", ".#...#..", ".#...#..", ".#...#..", ".######.", "......#."],
    "Ч": [".#....#.", ".#....#.", ".#....#.", "..#####.", "......#.", "......#.", "......#.", "........"],
    "Ш": ["#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#######.", "........"],
    "Щ": ["#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#######.", "......#."],
    "Ь": [".#......", ".#......", ".#......", ".#####..", ".#....#.", ".#....#.", ".#####..", "........"],
    "Ю": [".#..##..", ".#.#..#.", ".#.#..#.", ".###..#.", ".#.#..#.", ".#.#..#.", ".#..##..", "........"],
    "Я": ["..#####.", ".#....#.", ".#....#.", "..#####.", "...#..#.", "..#...#.", ".#....#.", "........"],
    "б": ["...####.", "..#.....", ".#......", ".#####..", ".##...#.", ".#....#.", "..####..", "........"],
    "в": ["........", "........", ".####...", ".#...#..", ".####...", ".#...#..", ".####...", "........"],
    "г": ["........", "........", ".#####..", ".#......", ".#......", ".#......", ".#......", "........"],
    "ґ": [".....#..", ".....#..", ".#####..", ".#......", ".#......", ".#......", ".#......", "........"],
    "д": ["........", "........", "..####..", "..#..#..", "..#..#..", "..#..#..", ".######.", ".#....#."],
    "є": ["........", "........", "..####..", ".#....#.", ".####...", ".#......", "..####..", "........"],
    "ж": ["........", "........", "#..#..#.", ".#.#.#..", "..###...", ".#.#.#..", "#..#..#.", "........"],
    "з": ["........", "........", "..####..", "......#.", "...###..", "......#.", "..####..", "........"],
    "и": ["........", "........", ".#....#.", ".#...##.", ".#..#.#.", ".##...#.", ".#....#.", "........"],
    "ї": ["..#..#..", "........", ".#....#.", ".#...##.", "....#...", "....#...", "...###..", "........"],
    "й": ["..#..#..", "...##...", ".#....#.", ".#...##.", ".#..#.#.", ".##...#.", ".#....#.", "........"],
    "к": ["........", "........", ".#...#..", ".#..#...", ".###....", ".#..#...", ".#...#..", "........"],
    "л": ["........", "........", "..#####.", "..#...#.", "..#...#.", ".##...#.", ".#....#.", "........"],
    "м": ["........", "........", ".#....#.", ".##..##.", ".#.##.#.", ".#....#.", ".#....#.", "........"],
    "н": ["........", "........", ".#....#.", ".#....#.", ".######.", ".#....#.", ".#....#.", "........"],
    "п": ["........", "........", ".######.", ".#....#.", ".#....#.", ".#....#.", ".#....#.", "........"],
    "т": ["........", "........", ".#####..", "...#....", "...#....", "...#....", "...#....", "........"],
    "ф": ["...#....", "...#....", "..###...", ".#.#.#..", ".#.#.#..", "..###...", "...#....", "...#...."],
    "ц": ["........", "........", ".#...#..", ".#...#..", ".#...#..", ".#...#..", ".######.", "......#."],
    "ч": ["........", "........", ".#....#.", ".#....#.", "..#####.", "......#.", "......#.", "........"],
    "ш": ["........", "........", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#######.", "........"],
    "щ": ["........", "........", "#..#..#.", "#..#..#.", "#..#..#.", "#..#..#.", "#######.", "......#."],
    "ь": ["........", "........", ".#......", ".#......", ".#####..", ".#....#.", ".#####..", "........"],
    "ю": ["........", "........", ".#..##..", ".#.#..#.", ".###..#.", ".#.#..#.", ".#..##..", "........"],
    "я": ["........", "........", "..#####.", ".#....#.", "..#####.", "..#...#.", ".#....#.", "........"],
    "«": ["........", "........", "...#.#..", "..#.#...", ".#.#....", "..#.#...", "...#.#..", "........"],
    "»": ["........", "........", "..#.#...", "...#.#..", "....#.#.", "...#.#..", "..#.#...", "........"],
    "—": ["........", "........", "........", "........", "########", "........", "........", "........"],
    "’": ["...##...", "....#...", "...#....", "........", "........", "........", "........", "........"],
    "…": ["........", "........", "........", "........", "........", "........", "#..#..#.", "........"],
}
# Marks above the 8 base rows (rows 0-2 of the 11-row cell): Й's breve and Ї's dots.
MARKS = {"Й": ["..#..#..", "...##...", "........"], "Ї": ["..#..#..", "........", "........"]}
# the 'ї' and 'й' above carry their marks inside the base rows (lowercase has room)
DRAWN["ї"] = ["..#..#..", "........", "...##...", "....#...", "....#...", "....#...", "...###..", "........"]

SHEET_STRIDE, CELL_HEIGHT, BASE_TOP, INK = 64, 11, 3, 6
F_GAME_ASCII = 0x30000


def _game_cell(game_font: bytes, ch: str) -> List[str]:
    index = CELL_OF[ch]
    o = F_GAME_ASCII + (index // 16) * 8 * SHEET_STRIDE + (index % 16) * 4
    rows = []
    for y in range(8):
        row = ""
        for x in range(8):
            b = game_font[o + y * SHEET_STRIDE + x // 2]
            row += "#" if ((b >> 4) if x & 1 else (b & 0xF)) else "."
        rows.append(row)
    return rows


def cyrillic_sheet(stock_sheet: bytes, game_font: bytes) -> bytes:
    """latin1.bin with the UA_CELLS drawn into cells 0x80..; the stock cells after them stay."""
    sheet = bytearray(stock_sheet)
    for ch, code in UA_CODE.items():
        base = _game_cell(game_font, HOMOGLYPHS[ch]) if ch in HOMOGLYPHS else DRAWN[ch]
        rows = MARKS.get(ch, ["........"] * BASE_TOP) + base
        cell = code - 0x80
        for y, row in enumerate(rows):
            for x, px in enumerate(row):
                o = (cell // 16 * CELL_HEIGHT + y) * SHEET_STRIDE + (cell % 16) * 4 + x // 2
                if x & 1:
                    sheet[o] = (sheet[o] & 0x0F) | ((INK if px == "#" else 0) << 4)
                else:
                    sheet[o] = (sheet[o] & 0xF0) | (INK if px == "#" else 0)
    return bytes(sheet)


# --- the patch file -----------------------------------------------------------------------------------------

def build_patch(doc: dict, scripts_only: bool = False, cells: bool = False) -> bytes:
    """The ps1text_<code>.bin patch of ``doc``. ``scripts_only``: the script blocks alone, without the Ukrainian
    glyphs, labels and messages: a pack of another language (ps1text_en_psp.bin), the rest stays stock.
    ``cells``: the scripts in cells mode (the module docstring); ships with ``serif_font_cells`` only."""
    pool = bytearray()
    ptrs: List[Tuple[int, int]] = []
    raws: List[Tuple[int, bytes]] = []

    def put(data: bytes) -> int:
        off = len(pool)
        pool.extend(data)
        while len(pool) % 4:
            pool.append(0)
        return off

    free = [list(run) for run in doc.get("free", [])]
    # The free runs over a scene's own IT/DE/ES/FR bodies (fixed before any run is consumed).
    homes = {block["name"]: [r for r in free if any(r[0] <= a < r[1] for a, _ in block.get("bodies", [])[2:])]
             for block in doc["blocks"] if block["kind"] == "script"}

    def place(data: bytes, runs: List[List[int]]) -> int:
        """The in-image home of a script body: the smallest of the scene's free runs that holds it."""
        fit = min((r for r in runs if r[1] - r[0] >= len(data)), key=lambda r: r[1] - r[0], default=None)
        if fit is None:
            raise ValueError(f"no free image run holds a script of {len(data)} bytes")
        at = fit[0]
        fit[0] += (len(data) + 3) & ~3
        return at

    for block in doc["blocks"]:
        kind = block["kind"]
        encode = CODECS[kind][1]
        if kind == "script":
            runs = homes[block["name"]]
            if not runs:
                raise ValueError(f"{block['name']}: no free runs of its own scene (document from an old unpack)")
            groups = (CELLS_MODE,) if cells else PACE_GROUPS
            for group in groups:  # the finest typewriter pace that fits the scene's data
                try:  # the length first, the home decides the pointers
                    at = place(encode_body(block["lines"], 0, group), runs)
                    break
                except ValueError:
                    if group == groups[-1]:
                        raise
            raws.append((at, encode_body(block["lines"], at, group)))
            raws.append((int(block["table"]), struct.pack(">I", at)))
            continue
        if scripts_only:
            continue
        end = b"\xff\x00" if kind in CELL_KINDS else b"\0"
        for line, slots in zip(block["lines"], block["slots"]):
            off = put(encode(line) + end)
            ptrs.extend((slot, off) for slot in slots)
    if not scripts_only:
        _ukrainian_raws(raws)

    out = bytearray(MAGIC + struct.pack(">II", 1, len(pool)) + pool)
    out += struct.pack(">I", len(ptrs))
    for slot, off in ptrs:
        out += struct.pack(">II", slot, off)
    out += struct.pack(">I", len(raws))
    for address, data in raws:
        out += struct.pack(">II", address, len(data)) + data + b"\0" * (-len(data) % 4)
    return bytes(out)


def _ukrainian_raws(raws: List[Tuple[int, bytes]]) -> None:
    """The in-place writes every Ukrainian pack carries: BIOS glyphs, ATT/DEF, the save message, Delete."""
    glyphs = bios_font.asset()
    raws.append((bios_font.CYRILLIC_GLYPHS, glyphs[:bios_font.CYRILLIC_BYTES]))
    raws.append((LATIN1_BLOCK, glyphs[bios_font.CYRILLIC_BYTES:]))
    raws.extend(STATUS_RAW)
    raws.extend(saved_raws())
    address, word = NAME_ENTRY_DELETE
    if len(encode_sel(word)) > 6:
        raise ValueError(f"name entry: {word!r} does not fit the six cells of Delete")
    raws.append((address, encode_sel(word) + b"\xff\x00"))


FONT_MAGIC = b"SOTNPS1F"
CELL_BYTES = CELL_HEIGHT * 4


def font_cells(sheets: dict) -> bytes:
    """ps1font_uk.bin: only the cells UA_CELLS take, cut from ``sheets`` ({0: latin1.bin, 1: latin1_upres.bin} as
    cyrillic_sheet() made them). Little-endian: magic, u32 version 1, u32 n, then n x {u8 code, u8 sheet, u16 0,
    44 bytes = one 8x11 cell, 4 bytes a row, left pixel in the low nibble}. The port writes them over the game's
    loaded sheets while the Ukrainian language is active and puts the stock cells back for the others."""
    records = []
    for index, sheet in sorted(sheets.items()):
        for code in sorted(UA_CODE.values()):
            cell = code - 0x80
            rows = [sheet[(cell // 16 * CELL_HEIGHT + y) * SHEET_STRIDE + (cell % 16) * 4:][:4] for y in range(CELL_HEIGHT)]
            records.append(struct.pack("<BBH", code, index, 0) + b"".join(rows))
    return FONT_MAGIC + struct.pack("<II", 1, len(records)) + b"".join(records)


def build_font_cells(stock_zip: str) -> bytes:
    """The Ukrainian cells drawn against the stock sheets of fonts.zip (an input only; the zip is not shipped)."""
    with zipfile.ZipFile(stock_zip) as z:
        game_font = z.read("F_GAME.bin")
        return font_cells({i: cyrillic_sheet(z.read(name), game_font)
                           for i, name in enumerate(("latin1.bin", "latin1_upres.bin"))})


def serif_font_cells() -> bytes:
    """ps1font_uk.bin of cells mode: every cell of ``dialogue_serif`` (the letters from 0x80, the punctuation
    after them) for both sheets, in the format of ``font_cells``. No stock pixel: the file needs no fonts.zip."""
    codes = {**UA_CODE, **CELL_PUNCT}
    if dialogue_serif.ORDER != UA_CELLS or set(dialogue_serif.DESIGN) != set(codes):
        raise ValueError("dialogue_serif does not hold the cells of UA_CELLS and its punctuation")
    records = []
    for sheet in (0, 1):
        for ch, code in sorted(codes.items(), key=lambda item: item[1]):
            rows = dialogue_serif.DESIGN[ch]
            if len(rows) != CELL_HEIGHT or any(len(row) != 8 for row in rows):
                raise ValueError(f"dialogue_serif: {ch!r} is not {CELL_HEIGHT} rows of 8")
            cell = bytes(sum((INK if row[x] == "#" else 0) << 4 * (x & 1) for x in (i, i + 1))
                         for row in rows for i in range(0, 8, 2))
            records.append(struct.pack("<BBH", code, sheet, 0) + cell)
    return FONT_MAGIC + struct.pack("<II", 1, len(records)) + b"".join(records)


def _write(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def is_document(value: Any) -> bool:
    return isinstance(value, dict) and value.get("format") == FORMAT and isinstance(value.get("blocks"), list)


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[0] == "unpack":
        doc = unpack(argv[1])
        os.makedirs(argv[2], exist_ok=True)
        path = os.path.join(argv[2], "ps1text.json")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        for block in doc["blocks"]:
            print(f"{block['name']}: {len(block['lines'])} units")
        print("wrote", path)
        return 0
    serif = "--cells" in argv  # cells mode: for a port build that draws script bytes 0x80.. as cells
    argv = [a for a in argv if a != "--cells"]
    if len(argv) == 4 and argv[0] == "build":
        with open(argv[1], encoding="utf-8") as f:
            doc = json.load(f)
        patch = build_patch(doc, cells=serif)
        _write(os.path.join(argv[3], "game", "MEDIA", "ps1text_uk.bin"), patch)
        cells = serif_font_cells() if serif else build_font_cells(argv[2])
        _write(os.path.join(argv[3], "game", "MEDIA", "ps1font_uk.bin"), cells)
        print(f"ps1text_uk.bin: {len(patch)} bytes, ps1font_uk.bin: {len(cells)} bytes, under {argv[3]}/game/MEDIA")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
