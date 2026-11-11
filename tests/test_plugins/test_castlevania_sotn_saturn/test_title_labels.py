"""Castlevania: Symphony of the Night (Saturn): the orange menu labels drawn in Ukrainian (title_labels)."""
import romhacking_root

import pytest
from PIL import Image

from plugins.castlevania_sotn_saturn import title_labels as T

WS = romhacking_root.under('Castlevania\\Symphony of the Night\\Saturn')
MENUS = WS / "source" / "title" / "TITLE_MENUS.BIN"
PALETTE = [(0, 0, 0, 0)] + [(i, i, i, 255) for i in range(1, 16)]
# one stock letter, enough for the shader to learn "shadow right and below, light top-left"
STOCK = {"I": ["....", "8112", "8112", "8112", "8112", "8112", "8112", "8112", "8112", "8112", "8112", ".222", "....",
               "...."]}


def test_drawn_letter_is_stroke_with_shadow_and_cut_to_its_ink():
    glyph = T.draw("Н", T.Shader(STOCK))
    assert len(glyph) == T.GLYPH_H and len({len(row) for row in glyph}) == 1
    assert glyph[T.CAP] == "812...812" and glyph[T.CAP + 5] == "811111112"     # light left, stroke, shadow right
    assert glyph[T.CAP + 11] == ".22....22" and glyph[T.CAP + 12] == "........."  # the shadow row, then nothing


def test_paint_places_each_line_and_counts_width():
    glyphs = T.font(STOCK)
    assert T.width("І\nНН", glyphs) == 2 * len(glyphs["Н"][0])
    image = Image.new("RGBA", (40, 40), T.tilemap.CLEAR)
    T.paint(image, PALETTE, glyphs, (2, 5), 3, "І\nН")
    px = image.load()
    assert px[3, 4] == PALETTE[1] and px[2, 4] == PALETTE[8]                  # 'І' is the stock 'I' at x 2
    assert px[6, 3 + T.LINE] == PALETTE[1] and px[6, 3 + T.LINE - 1] == T.tilemap.CLEAR


@pytest.mark.skipif(not MENUS.is_file(), reason="Symphony of the Night (Saturn) workspace not on disk")
def test_compose_packs_every_label_and_leaves_the_rest_of_the_screens():
    data = MENUS.read_bytes()
    out, stock, new = T.compose(data)
    assert len(out) <= len(data) + 32 * 300 and set(stock) == set(new) == set(range(8))
    for screen, x, y, w, h, english, ukrainian, *_ in T.LABELS:
        box = new[screen].crop((x, y, x + w, y + h)).getdata()
        assert any(p[3] for p in box), (screen, ukrainian)
    # the gothic heading of the data select screen is not touched
    top = (0, 16, 160, 64)
    assert new[1].crop(top).tobytes() == stock[1].crop(top).tobytes()
