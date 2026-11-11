"""Castlevania: Symphony of the Night (XBLA): the file select art records (ps1vram_uk.bin)."""
import os
import struct

import pytest

from plugins.castlevania_sotn_xbla import ps1_text
from plugins.castlevania_sotn_xbla import ps1_vram as V

Image = pytest.importorskip("PIL.Image")


def fake_vram() -> bytes:
    """Halfword = (y * 7 + x) & 0xFFFF, so every row hashes differently."""
    vram = bytearray(V.VRAM_W * V.VRAM_H * 2)
    for y in range(V.VRAM_H):
        for x in range(V.VRAM_W):
            struct.pack_into(">H", vram, (y * V.VRAM_W + x) * 2, (y * 7 + x) & 0xFFFF)
    return bytes(vram)


def test_pack_and_texels_round_trip_with_the_left_texel_in_the_low_nibble():
    assert V.pack([[1, 2, 3, 4]]) == b"\x43\x21" and V.texels([b"\x43\x21"]) == [[1, 2, 3, 4]]


def test_build_hashes_the_stock_and_carries_only_new_pixels():
    vram = fake_vram()
    data = V.build(vram)
    recs = V.parse(data)
    assert [(x, y, w, h) for x, y, w, h, *_ in recs] == [
        (768, 128, 32, 32), (768, 160, 32, 32), (768, 192, 32, 32), (768, 224, 32, 32), (800, 144, 32, 32),
        (896, 48, 32, 40), (896, 304, 32, 40)]
    for x, y, w, h, first, whole, body in recs:
        stock = V.stock_rows(vram, x, y, w, h)
        assert first == V.fnv(stock[0]) and whole == V.fnv(b"".join(stock)) and len(body) == w * h * 2
    sheet = V.texels([recs[5][6][i:i + 64] for i in range(0, len(recs[5][6]), 64)])
    cell = ps1_text.SEL_CODE["А"] - 0x60  # a look-alike: not drawn, the text takes the Latin cell
    assert sheet[0][cell * 8:cell * 8 + 8] == [0] * 8 and ps1_text.encode_sel("А") == bytes([ps1_text.CELL_OF["A"]])
    cell = ps1_text.SEL_CODE["Б"] - 0x60
    assert sheet[0][cell * 8:cell * 8 + 8] == [0] + [V.SHEET_INK] * 6 + [0]
    assert recs[5][6] == recs[6][6] and ps1_text.encode_sel("Б") == bytes([ps1_text.SEL_CODE["Б"]])
    assert len(data) == 16 + sum(16 + w * h * 2 for x, y, w, h, *_ in recs)


def test_quantize_makes_a_palette_label_with_an_outline():
    im = Image.new("RGB", (256, 64))
    im.paste((248, 208, 24), (64, 16, 192, 48))
    q = V.quantize(im)
    assert q.mode == "P" and q.size == (128, 32)
    assert q.getpixel((64, 16)) == 11 and q.getpixel((31, 16)) == V.OUTLINE and q.getpixel((0, 0)) == 0


def test_labels_in_the_plugin_are_ready_to_pack():
    for name in V.LABELS:
        assert len(V.label_nibbles(os.path.join(V.LABELS_DIR, f"{name}.png"))) == V.LABEL_H
