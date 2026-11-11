"""Castlevania: Symphony of the Night (XBLA): the file select screen's code-named messages (ps1code_uk.bin)."""
import pytest

from plugins.castlevania_sotn_xbla import ps1_code as C


def test_encode_closes_the_routines_traps():
    assert C.encode('a"b"') == b"a" + C.QUOTE + b"b" + C.QUOTE
    assert C.encode("1, 2.") == b"\x82\x50\x81\x43 \x82\x51\x81\x44"  # digits and punctuation full-width
    assert C.encode("ім’я") == b"\x86\x07\x84\x7d\x81\x66\x84\x91"
    for bad in ("a;b", "a/b", "Ґ", "(a)"):
        with pytest.raises(ValueError):
            C.encode(bad)


def test_cells_count_half_width_cells():
    assert C.cells(b"ab") == 2 and C.cells(b"\x84\x40") == 1.5 and C.cells(C.QUOTE) == 1.5


def test_gothic_table_and_words():
    data = C.build()
    parsed = C.parse(data)
    table = parsed[C.GOTHIC_TABLE]
    assert len(table) == 4 * (len(C.GOTHIC_SAME) + len(C.GOTHIC_DRAWN_LETTERS)) and 0 not in table[::4]
    assert table[:4] == bytes([0xC0, 128, 176, 12])  # А = stock a
    assert table[4 * len(C.GOTHIC_SAME):][:4] == bytes([0xC1, 0, 0, 29])  # Б = the first drawn cell
    assert data[data.index(table) + len(table)] == 0
    for address, text in C.GOTHIC_WORDS.items():
        assert parsed[address] == text.encode("cp1251") and all(c in C.GOTHIC_SAME or c in C.GOTHIC_DRAWN_LETTERS or c == " " for c in text)
    with pytest.raises(ValueError):
        C.build(gothic={0x82211D2C: "ҐРА"})
    assert C.parse(C.build(gothic={})).keys() == C.WORDS.keys()


def test_build_writes_every_word_once_in_the_ports_format():
    data = C.build()
    parsed = C.parse(data)
    assert len(parsed) == len(C.WORDS) + 1 + len(C.GOTHIC_WORDS) == 53 and data[:8] == C.MAGIC
    for address, text in C.WORDS.items():
        body = parsed[address]
        assert body == C.encode(text) and 0 not in body and C.cells(body) <= C.LINE_CELLS
        i = 0
        while i < len(body):  # single bytes are letters, digits or spaces; two-byte glyphs have no NUL half
            if body[i] >= 0x80:
                assert body[i + 1] != 0
                i += 2
            else:
                assert chr(body[i]).isalnum() or body[i] == 0x20
                i += 1


def test_build_refuses_a_long_line():
    with pytest.raises(ValueError):
        C.build({0x82211A6C: "Ц" * 19})
