"""Castlevania: Symphony of the Night (XBLA / NocturneRecomp): the MEDIA/strings_<code>.bin menu string tables.

File layout (big-endian): u32 count, then count 12-byte entries {text offset, font-name offset, scale * 1000},
offsets from the file start. Each entry's data follows the table in entry order: UTF-16BE text + 00 00, then the
font field ("Arial" + 00, a lone 00, or "null" without a terminator), with no padding. ``parse`` and ``build``
round-trip the shipped files byte for byte; the font field is kept raw (Latin-1) for that.

Picoripi document (``source/strings_<code>.json``)::

    {"format": "sotn-xbla-strings", "blocks": [{"name": "strings_en.bin", "lines": [...], "fonts": [...], "scales": [...]}]}

Command line::

    python -m plugins.castlevania_sotn_xbla.strings_bin unpack <MEDIA dir> <source dir>
    python -m plugins.castlevania_sotn_xbla.strings_bin build <translation json> <out .bin>
"""
from __future__ import annotations

import json
import os
import struct
import sys
from typing import Any, Dict, List

FORMAT = "sotn-xbla-strings"
_ENTRY = struct.Struct(">III")


def parse(data: bytes) -> List[Dict[str, Any]]:
    """Return ``[{"text", "font", "scale"}]`` in table order (``scale`` is the stored integer, x1000)."""
    (count,) = struct.unpack_from(">I", data, 0)
    entries = []
    for i in range(count):
        text_off, font_off, scale = _ENTRY.unpack_from(data, 4 + i * _ENTRY.size)
        end = text_off
        while data[end:end + 2] != b"\0\0":
            end += 2
        if font_off != end + 2:
            raise ValueError(f"entry {i}: font name does not follow its text")
        # The font field runs up to the next entry's text: "Arial\0", "\0", or an unterminated "null" (the
        # shipped files rely on the next text's high byte to end it), so it is kept as raw Latin-1.
        font_end = _ENTRY.unpack_from(data, 4 + (i + 1) * _ENTRY.size)[0] if i + 1 < count else len(data)
        entries.append({
            "text": data[text_off:end].decode("utf-16-be"),
            "font": data[font_off:font_end].decode("latin-1"),
            "scale": scale,
        })
    return entries


def build(entries: List[Dict[str, Any]]) -> bytes:
    table = bytearray(struct.pack(">I", len(entries)))
    pool = bytearray()
    base = 4 + len(entries) * _ENTRY.size
    for entry in entries:
        text_off = base + len(pool)
        pool += str(entry["text"]).encode("utf-16-be") + b"\0\0"
        font_off = base + len(pool)
        pool += str(entry.get("font", "Arial\0")).encode("latin-1")
        table += _ENTRY.pack(text_off, font_off, int(entry.get("scale", 1000)))
    return bytes(table + pool)


def to_document(name: str, entries: List[Dict[str, Any]]) -> dict:
    return {"format": FORMAT, "blocks": [{
        "name": name,
        "lines": [e["text"] for e in entries],
        "fonts": [e["font"] for e in entries],
        "scales": [e["scale"] for e in entries],
    }]}


def from_document(doc: dict) -> List[Dict[str, Any]]:
    block = doc["blocks"][0]
    return [{"text": text, "font": font, "scale": scale}
            for text, font, scale in zip(block["lines"], block["fonts"], block["scales"])]


def is_document(value: Any) -> bool:
    return isinstance(value, dict) and value.get("format") == FORMAT and isinstance(value.get("blocks"), list)


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[0] == "unpack":
        media, out_dir = argv[1], argv[2]
        os.makedirs(out_dir, exist_ok=True)
        for name in sorted(os.listdir(media)):
            if name.startswith("strings_") and name.endswith(".bin"):
                with open(os.path.join(media, name), "rb") as f:
                    data = f.read()
                entries = parse(data)
                assert build(entries) == data, f"{name}: round-trip differs"
                with open(os.path.join(out_dir, name[:-4] + ".json"), "w", encoding="utf-8", newline="\n") as f:
                    json.dump(to_document(name, entries), f, ensure_ascii=False, indent=1)
                print(f"{name}: {len(entries)} strings")
        return 0
    if len(argv) == 3 and argv[0] == "build":
        with open(argv[1], encoding="utf-8") as f:
            doc = json.load(f)
        data = build(from_document(doc))
        os.makedirs(os.path.dirname(os.path.abspath(argv[2])), exist_ok=True)
        tmp = argv[2] + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, argv[2])
        print(f"{argv[2]}: {len(data)} bytes")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
