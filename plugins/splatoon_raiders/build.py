"""Build of Splatoon Raiders (Nintendo Switch 2): a mods folder that NX2 loaders lay over the game's files.

N-Launcher reads ``sdmc:/switch/n-launcher/<title id>/mods/``, nx2-flow ``sdmc:/nx2-flow/<title id>/mods/``,
nx2-relink ``sdmc:/nx2-relink/<game>/mods/``: each replaces the game file of the same path (``Mals/...``,
``Font/...``) and adds nothing new. Checked on the console 2026-12-02 (N-Launcher 0.0.21, nx2-relink): the
Ukrainian text and the added letters show.

- Text. The project's blocks are ``USen.Product.110``; every message whose translation differs from the English
  goes into the same message of ``USen`` and ``EUen``, ``.100`` and ``.110`` (same members and labels in each).
- Fonts. The game's fonts hold Russian Cyrillic but not І Ї Є Ґ (і ї є ґ). A font archive edited in the project
  (``<translation>/../Font/Font.Nin_Ounce_NVN2.bfarc.zs``) is used as it is; otherwise the build adds them to
  every font that has Cyrillic (``UA_LETTERS``): І Ї are the glyphs of I Ï, Є is Э mirrored, Ґ is Г with an upturn
  drawn on. Placeholder shapes until drawn ones replace them.
- Size table. The game reserves memory for a file from ``System/Resource/ResourceSizeTable``; an entry is raised
  for a file that outgrew it, and the table is written only then.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

from core.containers import sarc
from core.font_formats import bfotf
from core.i18n import tr
from plugins.common.msbt import Msbt
from plugins.zelda_totk.restbl import Restbl, grown_like
from plugins.zelda_totk.tags import to_editor
from utils.atomic_io import atomic_write_bytes

from .config import FONT_ARCHIVE, SIZE_TABLES, TARGET_ARCHIVES, TEXT_ARCHIVE

UA_LETTERS = {"alias": {0x406: "I", 0x456: "i", 0x407: "Ï", 0x457: "ï"},
              "mirror": {0x404: "Э", 0x454: "э"},
              "upturn": {0x490: "Г", 0x491: "г"}}


def translated_messages(source_raw: bytes, translated_raw: bytes) -> Dict[Tuple[str, str], list]:
    """``{(member, label): message}`` of every message whose translation differs from the English."""
    source, translated = sarc.SarcContainer(source_raw), sarc.SarcContainer(translated_raw)
    found: Dict[Tuple[str, str], list] = {}
    for member in translated.list_files():
        if not member.endswith(".msbt"):
            continue
        old, new = Msbt(source.read_file(member)), Msbt(translated.read_file(member))
        if len(old.messages) != len(new.messages):
            raise ValueError(tr("{0}: the number of messages changed; only the text may change", member))
        for index, label in new.labels.items():
            if to_editor(new.messages[index], new.little) != to_editor(old.messages[index], old.little):
                found[(member, label)] = new.messages[index]
    return found


def graft(slot_raw: bytes, messages: Dict[Tuple[str, str], list]) -> Optional[bytes]:
    """The archive with the translated messages put in by member and label; None when nothing changed."""
    slot = sarc.SarcContainer(slot_raw)
    changed = False
    for member in slot.list_files():
        if not member.endswith(".msbt"):
            continue
        msbt = Msbt(slot.read_file(member))
        new = [messages.get((member, msbt.labels.get(i)), message) for i, message in enumerate(msbt.messages)]
        if any(a is not b for a, b in zip(new, msbt.messages)):
            slot.write_file(member, msbt.build(new))
            changed = True
    return slot.pack() if changed else None


# -- fonts -----------------------------------------------------------------------------------------------------

def _add_glyph(font, name: str, charstring, advance: int, lsb: int, like: str) -> None:
    cff = font["CFF "].cff
    top = cff.topDictIndex[0]
    strings = top.CharStrings
    strings.charStringsIndex.append(charstring)
    strings.charStrings[name] = len(strings.charStringsIndex) - 1
    top.charset.append(name)
    if hasattr(top, "FDSelect"):   # CID-keyed: the new glyph uses the private dict of the glyph it is made from
        select = top.FDSelect.gidArray[font.getGlyphID(like)]
        top.FDSelect.gidArray.append(select)
        charstring.private = top.FDArray[select].Private
    else:
        charstring.private = top.Private
    charstring.globalSubrs = cff.GlobalSubrs
    order = list(font.getGlyphOrder())   # for CFF this may be the charset itself, already holding ``name``
    if name not in order:
        order.append(name)
    font.setGlyphOrder(order)
    font["hmtx"][name] = (advance, lsb)
    if "vmtx" in font:
        font["vmtx"][name] = font["vmtx"][like]


def _new_name(font, cp: int) -> str:
    """A CID-keyed CFF font names glyphs by CID (``cid01234``): a new glyph takes the next free CID."""
    if hasattr(font["CFF "].cff.topDictIndex[0], "FDSelect"):
        cids = [int(n[3:]) for n in font.getGlyphOrder() if n.startswith("cid") and n[3:].isdigit()]
        return f"cid{max(cids) + 1:05d}"
    return f"uni{cp:04X}"


def add_ukrainian_letters(otf: bytes) -> Optional[bytes]:
    """The OpenType font with І і Ї ї Є є Ґ ґ added; None when it has no Cyrillic to make them from, or has them."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.reverseContourPen import ReverseContourPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    font = TTFont(io.BytesIO(otf), recalcTimestamp=False)   # same input, same bytes
    cmap = font.getBestCmap()
    if 0x404 in cmap:
        return None
    base = {c: cmap.get(ord(c)) for c in "IiÏïЭэГг"}
    if None in base.values():
        return None
    glyphs, hmtx = font.getGlyphSet(), font["hmtx"]
    adds = {cp: base[letter] for cp, letter in UA_LETTERS["alias"].items()}
    for cp, letter in UA_LETTERS["mirror"].items():
        source = base[letter]
        advance = hmtx[source][0]
        mirror = (-1, 0, 0, 1, advance, 0)
        pen = T2CharStringPen(advance, None)
        glyphs[source].draw(ReverseContourPen(TransformPen(pen, mirror)))
        bounds = BoundsPen(glyphs)
        glyphs[source].draw(TransformPen(bounds, mirror))
        name = _new_name(font, cp)
        _add_glyph(font, name, pen.getCharString(), advance, int(bounds.bounds[0]) if bounds.bounds else 0, source)
        adds[cp] = name
    for cp, letter in UA_LETTERS["upturn"].items():
        source = base[letter]
        advance, lsb = hmtx[source]
        bounds = BoundsPen(glyphs)
        glyphs[source].draw(bounds)
        x0, y0, x1, y1 = bounds.bounds
        stem, rise = (x1 - x0) * 0.22, (y1 - y0) * 0.2
        pen = T2CharStringPen(advance, None)
        glyphs[source].draw(pen)
        pen.moveTo((x1 - stem, y1 - 1))   # the upturn: a block on the right end of the top bar
        pen.lineTo((x1, y1 - 1))
        pen.lineTo((x1, y1 + rise))
        pen.lineTo((x1 - stem, y1 + rise))
        pen.closePath()
        name = _new_name(font, cp)
        _add_glyph(font, name, pen.getCharString(), advance, lsb, source)
        adds[cp] = name
    for subtable in font["cmap"].tables:
        if subtable.isUnicode():
            subtable.cmap.update(adds)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def font_archive(raw: bytes) -> Optional[bytes]:
    """The font archive with the Ukrainian letters in every font that lacks them; None when none needed it."""
    data, dict_id = sarc.decompress(raw)
    archive = sarc.SarcContainer(data)
    changed = False
    for member in archive.list_files():
        font = archive.read_file(member)
        if member.endswith(".bfotf") and bfotf.is_bfotf(font):
            otf, key = bfotf.decrypt(font)
            new = add_ukrainian_letters(otf)
            if new is not None:
                archive.write_file(member, bfotf.encrypt(new, key))
                changed = True
    return sarc.compress(archive.pack(), dict_id) if changed else None


# -- the whole build -------------------------------------------------------------------------------------------

def _unpacked(data: bytes) -> int:
    return len(sarc.decompress(data)[0]) if data[:4] == sarc.ZSTD_MAGIC else len(data)


def changes_of(source_dir: str, translation_dir: str,
               progress: Callable[[int, str], None] = lambda *_: None) -> Dict[str, bytes]:
    """``{path under romfs: new bytes}`` of the text archives, the font archive and, if needed, the size tables."""
    source = Path(source_dir)
    romfs = source.parent
    translated = Path(translation_dir) / TEXT_ARCHIVE
    if not translated.is_file():
        raise ValueError(tr("The translation has no translated text yet; nothing to build."))
    messages = translated_messages((source / TEXT_ARCHIVE).read_bytes(), translated.read_bytes())
    if not messages:
        raise ValueError(tr("The translation has no translated text yet; nothing to build."))
    changes: Dict[str, bytes] = {}
    for done, name in enumerate(TARGET_ARCHIVES):
        progress(done * 80 // len(TARGET_ARCHIVES), name)
        slot = source / name
        if slot.is_file():
            data, dict_id = sarc.decompress(slot.read_bytes())
            new = graft(data, messages)
            if new is not None:
                changes[f"Mals/{name}"] = sarc.compress(new, dict_id)
    progress(80, FONT_ARCHIVE)
    font_rel = FONT_ARCHIVE.removeprefix("romfs/")
    edited = Path(translation_dir).parent / font_rel
    original = romfs / font_rel
    if edited.is_file():
        changes[font_rel] = edited.read_bytes()
    elif original.is_file():
        fonts = font_archive(original.read_bytes())
        if fonts is not None:
            changes[font_rel] = fonts
    for table_rel in SIZE_TABLES:
        path = romfs.parent / table_rel
        if not path.is_file():
            continue
        data, dict_id = sarc.decompress(path.read_bytes())
        table = Restbl(data)
        for rel, new in changes.items():
            key, old = rel.removesuffix(".zs"), romfs / rel
            entry = table.size(key)
            if entry is not None and old.is_file():
                table.set_size(key, grown_like(entry, _unpacked(old.read_bytes()), _unpacked(new)))
        built = table.build()
        if built != data:
            changes[table_rel.removeprefix("romfs/")] = sarc.compress(built, dict_id)
    return changes


def build_mods(source_dir: str, translation_dir: str, output_dir: str,
               progress: Callable[[int, str], None], is_cancelled: Callable[[], bool]) -> str:
    """``output_dir/mods/<game path>`` for every changed file; returns the ``mods`` folder. Other files in the folder
    (another mod's) stay."""
    changes = changes_of(source_dir, translation_dir, progress)
    mods = Path(output_dir) / "mods"
    for rel, data in changes.items():
        if is_cancelled():
            return ""
        atomic_write_bytes(mods.joinpath(*rel.split("/")), data)
    progress(100, "")
    return str(mods)
