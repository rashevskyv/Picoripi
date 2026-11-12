"""Castlevania: Symphony of the Night (XBLA): the file select and HUD art records (ps1vram_uk.bin, hud_plates)."""
import os
import struct

import pytest

import romhacking_root
from plugins.castlevania_sotn_xbla import hud_plates as P
from plugins.castlevania_sotn_xbla import ps1_text
from plugins.castlevania_sotn_xbla import ps1_vram as V

Image = pytest.importorskip("PIL.Image")
IMAGE = romhacking_root.under(r"Castlevania\Symphony of the Night\Xbox 360\source\xex_image.bin")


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
        (896, 48, 32, 40), (896, 304, 32, 40), (832, 256, 32, 32), (800, 240, 20, 13),
        (976, 300, 16, 16), (720, 300, 16, 16), (976, 324, 16, 16), (720, 324, 16, 16), (68, 257, 24, 30)]
    for x, y, w, h, first, whole, body in recs:
        stock = V.stock_rows(vram, x, y, w, h)
        if (x, y) == (V.GOTHIC_X, V.GOTHIC_Y):
            assert first == whole == 0  # the port writes the gothic page from its word hook, not by VRAM look
        else:
            assert first == V.fnv(stock[0]) and whole == V.fnv(b"".join(stock))
        assert len(body) == w * h * 2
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


def test_gothic_sheet_fits_each_letter_in_a_ringed_cell():
    im = Image.new("L", (256, 64))
    im.paste(255, (10, 10, 50, 60))   # a 40 x 50 bar: one letter
    im.paste(140, (80, 30, 120, 60))  # a grey block: a second letter
    sheet = V.gothic_sheet(im, "БГ")
    assert sheet.mode == "P" and sheet.size == (128, 32)
    cells = [[sheet.getpixel((x, y)) for x in range(128)] for y in range(32)]
    assert cells[13][4:12] == [5] * 8 and cells[0][3] == V.GOTHIC_RING and cells[14][7] == V.GOTHIC_RING
    assert cells[0][0] == 0 and cells[13][16 + 4] == 4 and cells[13][2] == V.GOTHIC_RING
    with pytest.raises(ValueError):
        V.gothic_sheet(im, "БГД")
    marked = V.gothic_sheet(im, "ИЙ")  # Й = the И body under the hand-drawn breve
    assert marked.getpixel((16 + 5, 1)) == 5 and marked.getpixel((16 + 7, 2)) == 5  # the breve on rows 1-2
    assert marked.getpixel((16 + 7, 3)) == V.GOTHIC_RING and marked.getpixel((16 + 7, 4)) == 5  # the body from row 4


def hud_stock_plate():
    """A blue plate in a black frame (rows 0/15, columns 1/62, as stock) with a text texel the Ukrainian lines
    clear to blue and never re-ink, and the x of "x 00"."""
    rows = [[0] + [8] * 62 + [0]] + [[0, 8] + [P.BG] * 60 + [8, 0] for _ in range(14)] + [[0] + [8] * 62 + [0]]
    rows[8][36] = rows[10][39] = P.INK
    return rows


def test_hud_plates_keep_the_frame_and_the_counter_and_fit_the_text():
    for y, keep in ((P.RICHTER_Y, {(10, 39)}), (P.PAUSE_Y, set())):
        stock = hud_stock_plate()
        out = P.plate(stock, y)
        assert [r[:2] + r[62:] for r in out] == [r[:2] + r[62:] for r in stock] and out[0] == stock[0] and out[15] == stock[15]
        assert out[8][36] == P.BG == 9 and all(v in (P.BG, P.INK) for r in out[1:15] for v in r[2:62])
        assert {(r, c) for r, c in ((8, 36), (10, 39)) if out[r][c] == P.INK} == keep
        ink = {(r, c) for r in range(P.H) for c in range(P.W) if out[r][c] == P.INK and 0 < r < 15}
        assert ink and all(2 <= c <= 61 for _, c in ink)
        for font, text, x, top in P.LINES[y]:
            h = len(next(iter(font.values())))
            assert {r for r, _ in ink if top <= r < top + h} == set(range(top, top + h))


def test_hud_fonts_are_rectangular_and_a_line_too_wide_is_refused(monkeypatch):
    for font in (P.FONT6, P.FONT4):
        h = len(next(iter(font.values())))
        for ch, rows in font.items():
            assert len(rows) == h and len({len(r) for r in rows}) == 1 and set("".join(rows)) <= {"#", "."}, ch
    assert P.width(P.FONT4, "AT") == 7 and P.width(P.FONT4, "A T") == 8
    monkeypatch.setitem(P.LINES, P.PAUSE_Y, [(P.FONT4, "НАТИСНИ START START", 6, 9)])
    with pytest.raises(ValueError):
        P.plate(hud_stock_plate(), P.PAUSE_Y)


def test_gothic_page_is_one_constant():
    assert (V.GOTHIC_X, V.GOTHIC_Y) == (832, 256) and V.GOTHIC_PAGE == 29
    rows = V.label_nibbles(os.path.join(V.LABELS_DIR, "gothic.png"))
    assert {n for row in rows for n in row} <= set(V.GOTHIC_LEVELS)
    assert all(rows[y][x] < V.GOTHIC_INK for y in range(32) for x in range(128) if y % 16 in (0, 15) or x % 16 in (0, 15))
    for k in range(len(V.GOTHIC_DRAWN)):  # every drawn cell holds ink
        assert any(rows[(k // 8) * 16 + y][(k % 8) * 16 + x] == 5 for y in range(16) for x in range(16))


def test_banner_label_is_a_ramp_inside_the_stock_rectangle():
    x, y, w, h = V.BANNER
    assert [t for t, _ in V.BANNER_LINES] == ["Останній етап :", '"Кровні узи"']  # owner wording
    assert (x // 64 + y // 256 * 16, x * 4 - 64 * 4, y - 256) == (17, 16, 1)  # texture page 17, u 16.., v 1..
    rows = V.label_nibbles(os.path.join(V.LABELS_DIR, "bloodlines.png"), w, h)
    assert {n for row in rows for n in row} == set(range(16))
    assert not any(row[0] or row[1] or row[-2] or row[-1] for row in rows)
    assert any(rows[1]) and any(rows[-1]) and not any(rows[0])  # two lines: the first from row 1, the last on the bottom


def test_decompress_reads_every_op_of_the_stage_graphic_packer():
    table = bytes([0x15, 0x23, 0x61, 0, 0, 0, 0, 0])  # dictionary: one 5, two 3s, four zeros
    stream = bytes.fromhex("17233ab41235c0617890" "01f0")  # ops 1 2 3 4 5 6 7 8 9 0 15
    out = V.decompress(table + stream, V.IMAGE_BASE, 42)
    assert out == [7, 3, 3, 0xA, 0xB, 1, 2, 3, 0xC, 0xC, 0xC, 0, 0, 0, 0, 5, 3, 3, 0, 0, 0, 0] + [0] * 20
    with pytest.raises(ValueError, match="42 texels, expected 40"):
        V.decompress(table + stream, V.IMAGE_BASE, 40)
    with pytest.raises(ValueError, match="dictionary byte 00"):
        V.decompress(table + bytes.fromhex("a0"), V.IMAGE_BASE, 40)


def test_zone_labels_are_a_strip_cut_in_two_as_the_stage_draws_it():
    for code in V.ZONE_NAMES:
        rows = V.label_nibbles(os.path.join(V.LABELS_DIR, f"zone_{code}.png"), V.ZONE_W, V.ZONE_ROWS)
        left = [row[:V.STRIP_CUT] for row in rows[:V.STRIP_ROWS]]
        right = [row[V.STRIP_U:] for row in rows[V.STRIP_V:V.STRIP_V + V.STRIP_ROWS]]
        assert any(map(any, left)) and any(map(any, right)), code
        inside = sum(n > 0 for half in (left, right) for row in half for n in row)
        assert sum(n > 0 for row in rows for n in row) == inside, code  # no ink outside the two halves
        strip = [a + b for a, b in zip(left, right)]
        inked = [x for x in range(V.STRIP_W) if any(row[x] for row in strip)]
        assert 8 <= inked[0] and inked[-1] <= 231 and abs(inked[0] - (V.STRIP_W - 1 - inked[-1])) <= 2, code  # centred
    note = V.label_nibbles(os.path.join(V.LABELS_DIR, "zone_NO1_elevator.png"), V.ZONE_W, V.ZONE_ROWS)
    assert any(map(any, note[:22])) and not any(map(any, note[22:]))  # one line in the stock rows
    assert {n for row in note for n in row} >= {0, 1, 15}  # the dark ring around the ink


def test_real_image_gives_one_record_a_zone_name_hashed_against_the_stock_graphic():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    with open(IMAGE, "rb") as f:
        image = f.read()
    recs = V.zone_records(image)
    assert [r[0] for r in recs] == [f"zone_{code}" for code in (*V.ZONE_NAMES, *V.ZONE_NOTES)] and len(recs) == 14
    stock = V.decompress(image, V.ZONE_NAMES["CAT"][0])  # "Catacombs": the C from row 9, the b down to row 64 + 26
    width = V.ZONE_W * 4
    inked = [r for r in range(V.ZONE_ROWS) if any(stock[r * width:(r + 1) * width])]
    assert (inked[0], inked[-1]) == (9, 90)
    name, x, y, w, h, art, rows = next(r for r in recs if r[0] == "zone_CAT")
    assert (x, y, w, h) == (V.ZONE_X, V.ZONE_Y + 9, V.ZONE_W, len(art)) and len(rows) == h and 9 + h >= 91
    assert rows[0] == V.pack([stock[9 * width:10 * width]]) and any(rows[0])  # the first row holds ink: a cheap hash
    data = V.build(fake_vram(), hud_vram=fake_vram(), image=image)
    assert len(V.parse(data)) == len(V.records(fake_vram(), hud_vram=fake_vram())) + 14


def test_a_tight_line_is_one_picture_across_its_spare_cells():
    sheet = V.sel_cells()
    codes, xs = ps1_text.sel_tight()["чорного мармуру"]
    strip = [[n for code in codes for n in sheet[(code // 16 - V.SEL_FIRST_ROW) * 8 + y][(code % 16) * 8:][:8]]
             for y in range(8)]
    drawn = ps1_text.DRAWN["ч"]
    for ch, x in ((drawn, xs[0]), (V.SEL_ALIKE["у"], xs[-1])):  # the first and the last letter, at their pitch
        assert [[bool(n) for n in row[x:x + 8]] for row in strip] == [[p == "#" for p in row] for row in ch]
    columns = [any(row[x] for row in strip) for x in range(len(strip[0]))]
    assert not any(columns[7 * 7:7 * 7 + 5 + 1]) and len(columns) == 104  # the space; 13 of the window's 14 cells


def test_the_name_and_place_art_keeps_the_stock_levels_and_the_colon_columns():
    x, y, w, h = V.NAME_PLACE
    art = V.label_nibbles(os.path.join(V.LABELS_DIR, "name_place.png"), w, h)
    assert max(n for row in art for n in row) == 5  # the stock art's brightest level
    for first in (33, 73):  # the colons: two dots on their stock texels, a blank column on each side
        assert not any(row[first - 1] or row[first + 4] for row in art)
        assert [any(row[first:first + 4]) for row in art] == [True] * 4 + [False] * 5 + [True] * 4
