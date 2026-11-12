"""Castlevania: Symphony of the Night (XBLA): the PS1-side text codecs, the patch file and the Ukrainian 8x8 cells.

The unit tests use synthetic bytes; the real-data test unpacks the decrypted game image (``source/xex_image.bin`` in
the owner workspace, see ``tests/romhacking_root.py``) and skips when it is missing.
"""
import re
import struct

import pytest

import romhacking_root
from plugins.castlevania_sotn_xbla import bios_font
from plugins.castlevania_sotn_xbla import ps1_text as P
from plugins.castlevania_sotn_xbla.rules import GameRules

IMAGE = romhacking_root.under(r"Castlevania\Symphony of the Night\Xbox 360\source\xex_image.bin")


def test_menu_cells_round_trip_and_ukrainian_letters_take_latin1_cells():
    raw = b"\x2d\x4f\x4e\x53\x54\x45\x52\x00\x56\x49\x41\x4c\x00\x11"  # "Monster vial 1"
    assert P.decode_menu(raw) == "Monster vial 1"
    assert P.encode_menu("Monster vial 1") == raw
    assert P.encode_menu("Ґ") == bytes([0x01, P.UA_CODE["Ґ"]])
    assert P.decode_menu(b"\x01\xc9") == "É"
    assert P.encode_menu("É{FF 00}") == b"\x01\xc9\xff\x00"


def test_speaker_names_are_one_sheet_cell_a_letter_with_latin_twins():
    # The bytes the port saw correct in game (the name drawer: cell = byte, no 01 xx escape, FF 00 ends).
    assert P.encode_sel("Ріхтер") + b"\xff\x00" == bytes.fromhex("304958974550FF00")
    assert P.encode_sel("Дракула") + b"\xff\x00" == bytes.fromhex("6550418F599041FF00")
    assert P.decode_sel(bytes.fromhex("6550418F599041")) == "Дpaкyлa"  # a twin reads back as its Latin cell
    doc = {"format": P.FORMAT, "blocks": [{"name": "speaker names", "kind": "sel", "lines": ["Ріхтер", "Дракула"],
                                           "slots": [[0x82D56F38, 0x82CD353C], [0x82D56F3C]]}]}
    data = P.build_patch(doc)
    assert data[16:36] == bytes.fromhex("304958974550FF00") + bytes.fromhex("6550418F599041FF00") + bytes(3)
    assert struct.unpack_from(">I7I", data, 36)[1:] == (0x82D56F38, 0, 0x82CD353C, 0, 0x82D56F3C, 8, 3 + len(P.STATUS_RAW) + len(P.saved_raws()))
    with pytest.raises(ValueError):
        P.encode_sel("Ёж")
    assert len(P.SPEAKER_SLOTS) == len(set(P.SPEAKER_SLOTS)) == 13


def test_cstr_uses_shift_jis_cyrillic_and_private_cells_for_the_ukrainian_only_letters():
    raw = b"Displays enemy\x81fs name"
    assert P.decode_cstr(raw) == "Displays enemy’s name"
    assert P.encode_cstr("Displays enemy’s name") == raw
    assert P.encode_cstr("Сувій феї") == "Сув".encode("cp932") + b"\x86\x07" + "й феї"[:-1].encode("cp932") + b"\x86\x05"
    assert P.encode_cstr("Ім’я") == b"\x86\x06" + "м’я".encode("cp932")
    assert P.encode_cstr("Ґ") == b"\x86\x00" and P.decode_cstr(b"\x86\x69") == "é"
    with pytest.raises(ValueError):
        P.encode_cstr("\u0100")


def test_script_splits_at_close_box_and_round_trips_ops_newlines_and_accents():
    body = b"\x0c\0\0\0\0\x02\x04Die monster.\x01\x03\x1cYou don't\x06\x05\x01\x81\x1a\xc9t\x1a\xe9\x06\x00"
    units = P.split_script(body)
    assert len(units) == 3 and units[0].endswith(b"\x06") and units[2] == b"\x00"
    text = P.decode_script(units[0])
    assert text == "{0C 00 00 00 00}{02 04}Die monster.\n{03 1C}You don't{06}"
    assert P.decode_script(units[1]) == "{05 01 81}Été{06}"
    assert b"".join(P.encode_script(P.decode_script(u)) for u in units) == body
    assert P.encode_script("Її") == bytes([0x1A, P.UA_CODE["Ї"], 0x1A, P.UA_CODE["ї"]])
    assert P.script_end(body) == len(body)


def test_script_jump_pointers_are_symbolic_and_follow_the_text():
    base = 0x82D55910
    # box 0: a SWITCH op whose second pointer jumps to op 0 of box 1 (the 0x19 label); box 1: label, text, close.
    raw = [bytes.fromhex("0E8314E7CE") + struct.pack(">I", base + 12) + b"Hi\x06", b"\x19\x03\x08ok\x06", b"\x00"]
    units = [P.decode_script(u, P.script_symbols(raw, base)) for u in raw]
    assert units[0] == "{0E 83 14 E7 CE @1.0}Hi{06}" and units[1] == "{19}{03 08}ok{06}"
    assert P.encode_body(units, base) == b"".join(raw)
    units[0] = "{0E 83 14 E7 CE @1.0}Привіт{06}"  # longer text: the jump still lands on the label
    body = P.encode_body(units, 0x82D55E18)
    assert struct.unpack_from(">I", body, 5)[0] == 0x82D55E18 + body.index(b"\x19")
    with pytest.raises(ValueError):
        P.encode_body(["{0C @1.9}{06}", "{00}"], base)


def test_build_patch_lays_out_pool_pointers_and_raw_writes():
    doc = {"format": P.FORMAT, "blocks": [
        {"name": "relics", "kind": "cstr", "lines": ["Душа"], "slots": [[0x82E04730, 0x82E04734]]}]}
    data = P.build_patch(doc)
    assert data[:8] == P.MAGIC and struct.unpack_from(">II", data, 8) == (1, 12)
    assert data[16:25] == "Душа".encode("cp932") + b"\0"
    at = 28
    n = struct.unpack_from(">I", data, at)[0]
    assert n == 2
    ptrs = [struct.unpack_from(">II", data, at + 4 + 8 * i) for i in range(n)]
    assert ptrs == [(0x82E04730, 0), (0x82E04734, 0)]
    at += 4 + 8 * n
    m = struct.unpack_from(">I", data, at)[0]
    # the BIOS font's Cyrillic glyphs, the private Latin-1 cells, ATT/DEF, the save message, Delete
    assert m == 3 + len(P.STATUS_RAW) + len(P.saved_raws())
    glyphs = bios_font.asset()
    address, length = struct.unpack_from(">II", data, at + 4)
    assert (address, length) == (bios_font.CYRILLIC_GLYPHS, bios_font.CYRILLIC_BYTES)
    assert data[at + 12:at + 12 + length] == glyphs[:length]
    at += 12 + length
    address, length = struct.unpack_from(">II", data, at)
    assert (address, length) == (P.LATIN1_BLOCK, 36 * len(P.CSTR_PRIVATE))
    assert data[at + 8:at + 8 + length] == glyphs[bios_font.CYRILLIC_BYTES:]
    at += 8 + length
    for address, raw in [*P.STATUS_RAW, *P.saved_raws()]:  # the letter list and ATT/DEF cell indexes, padded to 4
        assert struct.unpack_from(">II", data, at) == (address, len(raw)) and data[at + 8:at + 8 + len(raw)] == raw
        at += 8 + (len(raw) + 3) // 4 * 4
    assert data[at:] == struct.pack(">II", 0x82211D44, 8) + bytes.fromhex("23974550978BFF00")  # «Стерти» over Delete
    assert [a for a, _ in P.STATUS_RAW] == [0x821FF4DC, 0x821FF4D4, 0x821FF4CC]


def test_build_patch_places_scripts_in_the_smallest_free_run_of_their_own_scene():
    # Runs: a big one of another scene, the scene's own ES body (0x100 B) and FR body (0x10 B).
    free = [[0x82C00000, 0x82C01000], [0x82D56000, 0x82D56100], [0x82D55E18, 0x82D55E28]]
    bodies = [[0x82D55910, 0x278], [0x82D55B88, 0x290], [0x82D56300, 0x80], [0x82D56600, 0x80],
              [0x82D56000, 0x100], [0x82D55E18, 0x10]]
    doc = {"format": P.FORMAT, "free": free, "blocks": [
        {"name": "s", "kind": "script", "table": 0x82D55DEC, "bodies": bodies, "lines": ["Hi{06}", "{00}"],
         "slots": [[], []]}]}
    data = P.build_patch(doc)
    assert struct.unpack_from(">II", data, 8) == (1, 0) and struct.unpack_from(">I", data, 16) == (0,)
    assert struct.unpack_from(">I", data, 20) == (2 + 3 + len(P.STATUS_RAW) + len(P.saved_raws()),)
    assert data[24:36] == struct.pack(">II", 0x82D55E18, 4) + b"Hi\x06\x00"
    assert data[36:48] == struct.pack(">II", 0x82D55DEC, 4) + struct.pack(">I", 0x82D55E18)
    with pytest.raises(ValueError):  # the other scene's run never takes this scene's body
        P.build_patch({"format": P.FORMAT, "free": [free[0], [0x82D55E18, 0x82D55E1A]], "blocks": doc["blocks"]})
    # scripts_only (ps1text_en_psp.bin): the same script records, no menu strings and no Ukrainian raws
    doc["blocks"].append({"name": "relics", "kind": "cstr", "lines": ["Soul"], "slots": [[0x82E04730]]})
    data = P.build_patch(doc, scripts_only=True)
    assert data == P.MAGIC + struct.pack(">IIII", 1, 0, 0, 2) + struct.pack(">II", 0x82D55E18, 4) + b"Hi\x06\x00" \
        + struct.pack(">III", 0x82D55DEC, 4, 0x82D55E18)


def test_cyrillic_sheet_copies_homoglyphs_from_the_game_font_and_draws_the_rest():
    game = bytearray(0x30000 + 6 * 8 * P.SHEET_STRIDE)
    a = P.CELL_OF["A"]
    for y in range(8):  # a solid 8x8 'A' cell
        o = P.F_GAME_ASCII + (a // 16) * 8 * P.SHEET_STRIDE + (a % 16) * 4 + y * P.SHEET_STRIDE
        game[o:o + 4] = b"\x11\x11\x11\x11"
    sheet = P.cyrillic_sheet(bytes(16 * 8 * P.SHEET_STRIDE * P.CELL_HEIGHT // 8), bytes(game))
    cell = P.UA_CODE["А"] - 0x80
    row = (cell // 16 * P.CELL_HEIGHT + P.BASE_TOP) * P.SHEET_STRIDE + (cell % 16) * 4
    assert sheet[row:row + 4] == bytes([P.INK | P.INK << 4] * 4)
    cell = P.UA_CODE["Б"] - 0x80
    row = (cell // 16 * P.CELL_HEIGHT + P.BASE_TOP) * P.SHEET_STRIDE + (cell % 16) * 4
    assert sheet[row:row + 4].hex() == "60666606"  # ".######." as low-nibble-first pixels
    assert len(P.UA_CELLS) == len(set(P.UA_CELLS)) and all(ch in P.HOMOGLYPHS or ch in P.DRAWN for ch in P.UA_CELLS)
    cells = P.font_cells({0: sheet, 1: sheet})
    assert cells[:8] == P.FONT_MAGIC and struct.unpack_from("<II", cells, 8) == (1, 2 * len(P.UA_CELLS))
    record = cells[16 + 48 * sorted(P.UA_CODE.values()).index(P.UA_CODE["Б"]):][:48]
    assert record[:4] == bytes([P.UA_CODE["Б"], 0, 0, 0]) and record[4 + 4 * P.BASE_TOP:][:4].hex() == "60666606"


def test_rules_accept_the_document_and_keep_slots_on_save():
    doc = {"format": P.FORMAT, "blocks": [{"name": "relics", "kind": "cstr", "lines": ["Soul of Bat"],
                                           "slots": [[0x82E04730]]}]}
    rules = GameRules()
    data, names = rules.load_data_from_json_obj(doc)
    assert data == [["Soul of Bat"]] and names == {"0": "relics"}
    saved = rules.save_data_to_json_obj([["Душа кажана"]], names)
    assert saved["blocks"][0]["slots"] == [[0x82E04730]] and saved["blocks"][0]["lines"] == ["Душа кажана"]
    assert P.is_document(saved)


def test_real_image_unpacks_every_table_byte_exact():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    doc = P.unpack(str(IMAGE))
    by = {b["name"]: b for b in doc["blocks"]}
    assert by["relics"]["lines"][0] == "Soul of Bat" and by["item names"]["lines"][1] == "Monster vial 1"
    assert by["spell names"]["lines"][0] == "Dark Metamorphosis"
    assert by["menu words"]["lines"][1] == "STR"  # the status screens' own copies of the slot follow the word
    assert {0x82E00034, 0x82E403CC} <= set(by["menu words"]["slots"][1])
    assert by["equip names"]["lines"][45] == "Dragon helm" and by["equip names"]["fr"][45] == "Heaume dragon"
    assert by["equip descriptions"]["lines"][45] == "Frightens enemy， lowers DEF"
    assert by["system help"]["lines"][0] == "Button set－up" and len(by["system help"]["de"]) == 7
    assert by["name entry labels"]["lines"] == ["Select", "Decide", "Cancel", "Input", "Not for-", "Yes", "No",
                                                "Confirm", "Error", "matted"]
    names = by["speaker names"]
    assert names["kind"] == "sel" and names["lines"] == [
        "Richter", "Dracula", "Richter", "Alucard", "Maria", "Shaft", "Death", "Lisa", "Succubus",
        "Master Librarian", "Ferryman", "Alucard", "Maria"]
    assert len(names["slots"][0]) == 4 and 0x82D5C9B4 in names["slots"][0]
    assert [len(s) for s in names["slots"]] == [4, 2, 1, 14, 6, 2, 2, 1, 1, 1, 1, 1, 1]  # the 16 tables + file select
    assert by["status labels"]["lines"] == ["ATT", "DEF"] and 0x82D3DE80 in by["status labels"]["slots"][0]
    areas = by["area names"]  # the file select: two lines a stage, a unit a slot, the empty lines left out
    assert areas["kind"] == "sel" and len(areas["lines"]) == 44 and areas["lines"][:2] == ["Marble", "Gallery"]
    assert areas["slots"][0] == [P.AREA_NAMES] and areas["lines"][-1] == "Entrance"
    reverse = [slots[0] for line, slots in zip(areas["lines"], areas["slots"]) if line == "Reverse"]
    assert reverse == [0x82D5C458, 0x82D5C488, 0x82D5C498, 0x82D5C4A0, 0x82D5C4A8]
    menu_reverse = by["menu words"]["slots"][by["menu words"]["lines"].index("Reverse")]
    assert not set(reverse) & set(menu_reverse)  # the menu word shares the string, not the area slots
    scripts = [b for b in doc["blocks"] if b["kind"] == "script"]
    assert len(scripts) == 27 and by["script 82D55DEC"]["lines"][0].endswith("in this world!{03 30}{06}")
    assert by["script 82D55DEC"]["ja"][0].endswith("お前の住む世界ではない。{03 3C}{06}")


def test_a_tight_file_select_line_takes_spare_sheet_cells_within_the_window():
    codes, xs = P.sel_tight()["чорного мармуру"]
    assert len(codes) == 13 and xs[:2] == [0, 7] and xs[8] == 7 * 7 + 5  # 7 px a letter, 5 px the space
    assert P.encode_sel("чорного мармуру") == bytes(codes) and len(P.encode_sel("Галерея")) == 7
    used = [c for line_codes, _ in P.sel_tight().values() for c in line_codes]
    letters = {P.SEL_CODE[ch] for ch in P.UA_CELLS if ch not in P.HOMOGLYPHS}
    assert len(used) == len(set(used)) and not set(used) & letters and all(0x60 <= c < 0xB0 for c in used)
    assert P.encode_sel("чорного") == bytes([P.SEL_CODE["ч"], P.CELL_OF["o"], P.CELL_OF["p"], P.SEL_CODE["н"],
                                              P.CELL_OF["o"], P.SEL_CODE["г"], P.CELL_OF["o"]])


def test_the_save_message_fits_its_string_and_its_latin_letters_take_the_ukrainian_design():
    (address, data), *glyphs = P.saved_raws()
    assert address == 0x821FEC80 and len(data) == 16 and data.endswith(b"\0")
    assert data.rstrip(b"\0") == bytes.fromhex("8448 8471 65 70 65 8477 65 847E 6F 8144")  # Збережено．
    assert [len(g) for _, g in glyphs] == [30, 30, 30]
    if IMAGE.is_file():
        image = IMAGE.read_bytes()
        assert image[address - P.BASE:address - P.BASE + 16] == b"Data saved\x81\x44".ljust(16, b"\0")
        assert [at for at, _ in glyphs] == [bios_font.glyph_address(image, 0x8220 + ord(c)) for c in "epo"]


def _script_items(body: bytes):
    """(kind, bytes) of a script body: "op", "cell" (1A xx), "glyph", "lf"."""
    i = 0
    while i < len(body):
        n = P._op_len(body, i)
        b = body[i]
        kind = "lf" if b == P.SCRIPT_LF else "cell" if b == 0x1A else "op" if b < 0x20 else "glyph"
        yield kind, body[i:i + n]
        i += n


def _typing(body: bytes, cells_wait: bool):
    """(the ops less the waits that directly pace 1A cells, the ticks the interpreter spends) for a body.
    sub_82427488: a plain glyph waits the speed of the last 02 n, 03 n waits n, a 1A cell waits nothing
    (``cells_wait``: count it as a plain glyph, the pace a letter should have)."""
    ops, ticks, speed, owed = [], 0, 0, 0
    for kind, data in _script_items(body):
        if kind == "op" and data[0] == P.SCRIPT_WAIT and owed and data[1] <= owed:
            owed -= data[1]  # a wait the builder added for the cells before it
            ticks += data[1] + 1
            continue
        if kind == "op":
            assert not owed, "a 1A letter with no wait before the next op"
            ops.append(data)
            if data[0] == P.SCRIPT_SPEED:
                speed = data[1]
            if data[0] == P.SCRIPT_WAIT:
                ticks += data[1] + 1
        elif kind == "glyph" or (kind == "cell" and cells_wait):
            ticks += speed + 1
        elif kind == "cell":
            owed += speed
    assert not owed
    return ops, ticks


def test_ukrainian_letters_keep_the_typewriter_pace_of_a_plain_glyph():
    box = "{05 00 00}{0B}{02 04}Згинь!\n{03 1C}{02 02}Тобі не місце{03 30}{06}"
    plain, paced = P.encode_script(box), P.encode_body([box], 0)
    assert plain[4:13] == bytes([2, 4, 0x1A, P.UA_CODE["З"], 0x1A, P.UA_CODE["г"], 0x1A, P.UA_CODE["и"], 0x1A])
    # З г и н ь: a cell and a wait of the speed each; Т, о, і, е, с are the ASCII twins T, o, i, e, c with no wait
    assert paced[4:18] == bytes([2, 4, 0x1A, P.UA_CODE["З"], 3, 4, 0x1A, P.UA_CODE["г"], 3, 4, 0x1A, P.UA_CODE["и"], 3, 4])
    assert b"To" + bytes([0x1A, P.UA_CODE["б"], 3, 2]) + b"i " in paced
    ops, ticks = _typing(paced, False)
    assert (ops, ticks) == _typing(plain, True)
    for group in P.PACE_GROUPS[1:]:  # coarser: fewer waits, the same ops and the same time less a tick a letter
        coarse = P.encode_body([box], 0, group)
        assert len(coarse) < len(paced) and _typing(coarse, False)[0] == ops
    # @u.k counts the stock ops: the close op of box 0 is op 1 and sits after the added wait
    body = P.encode_body(["{02 03}Ї{06}", "{0F @0.1}{00}"], 0x100)
    assert body == bytes([2, 3, 0x1A, P.UA_CODE["Ї"], 3, 3, 6, 0x0F, 0, 0, 1, 6, 0])


def test_every_stock_dialogue_box_keeps_its_op_sequence_when_its_text_is_ukrainian():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    scripts = [b for b in P.unpack(str(IMAGE))["blocks"] if b["kind"] == "script"]
    assert len(scripts) == 27
    for block in scripts:
        ua = ["".join(part if i % 2 else "".join("\n" if ch == "\n" else " " if ch == " " else "жо"[k % 2]
                                                  for k, ch in enumerate(part))
                      for i, part in enumerate(re.split(r"(\{[^}]*\})", line))) for line in block["lines"]]
        stock = _typing(P.encode_body(block["lines"], 0), True)
        for group in (1, 3):
            assert _typing(P.encode_body(ua, 0, group), False)[0] == stock[0], block["name"]


def test_cells_mode_writes_one_cell_byte_a_letter_and_no_wait():
    box = "{05 00 00}{0B}{02 04}Згинь, Тобі!\n{03 30}{06}"
    body = P.encode_body([box], 0, P.CELLS_MODE)
    text = [P.UA_CODE[ch] for ch in "Згинь"] + [P.CELL_PUNCT[","], 0x20] + [P.UA_CODE[ch] for ch in "Тобі"]
    assert body == bytes([5, 0, 0, 0x0B, 2, 4, *text, P.CELL_PUNCT["!"], P.SCRIPT_LF, 3, 0x30, 6])
    assert P.CELL_PUNCT == {ch: 0xC7 + i for i, ch in enumerate("!,-.:?")}
    assert P.UA_CODE["Т"] == 0x96 and ord("T") not in body  # a twin is its own cell, not the ASCII glyph
    # @u.k: a cell byte is one glyph, so the close op of box 0 is op 1 right after the two letters
    assert P.encode_body(["{02 03}Її{06}", "{0F @0.1}{00}"], 0x100, P.CELLS_MODE) == bytes(
        [2, 3, P.UA_CODE["Ї"], P.UA_CODE["ї"], 6, 0x0F, 0, 0, 1, 4, 0])
    with pytest.raises(ValueError, match="no cell"):
        P.encode_body(["{02 03}é{06}"], 0, P.CELLS_MODE)


def test_cells_mode_keeps_every_stock_box_byte_for_byte_outside_its_text():
    if not IMAGE.is_file():
        pytest.skip(f"no decrypted image at {IMAGE}")
    for block in (b for b in P.unpack(str(IMAGE))["blocks"] if b["kind"] == "script"):
        ua = ["".join(part if i % 2 else "".join(ch if ch in "\n " else "жо,"[k % 3] for k, ch in enumerate(part))
                      for i, part in enumerate(re.split(r"(\{[^}]*\})", line))) for line in block["lines"]]
        stock, cells = P.encode_body(block["lines"], 0), P.encode_body(ua, 0, P.CELLS_MODE)
        assert _ops(cells, True) == _ops(stock, False), block["name"]  # the same ops in the same order, no wait added


def _ops(body: bytes, cells: bool):
    out, i = [], 0
    while i < len(body):
        n = P._op_len(body, i, cells)
        if body[i] < 0x20 and body[i] not in (P.SCRIPT_LF, 0x1A):
            out.append(body[i:i + n])
        i += n
    return out


def test_serif_font_cells_hold_every_cell_of_both_sheets():
    data = P.serif_font_cells()
    assert data[:8] == P.FONT_MAGIC and struct.unpack_from("<II", data, 8) == (1, 154)
    records = [data[16 + 48 * i:16 + 48 * (i + 1)] for i in range(154)]
    assert [(r[0], r[1]) for r in records] == [(code, sheet) for sheet in (0, 1) for code in range(0x80, 0xCD)]
    rows = P.dialogue_serif.DESIGN["Б"]
    cell = records[1][4:]
    drawn = ["".join("#" if (cell[4 * y + x // 2] >> 4 * (x & 1)) & 15 else "." for x in range(8)) for y in range(11)]
    assert drawn == rows and set(cell) <= {0, P.INK, P.INK << 4, P.INK * 0x11}
    assert records[77][4:] == records[0][4:]  # the two sheets take the same cells
