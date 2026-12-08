"""Game textures as editable RGBA images, with one backend per file format.

A backend module has ``read(data, params) -> [Texture]`` and ``write(data, images, params) -> bytes``
(``images``: texture index -> new RGBA image of the same size). Writing changes the pixel data in
place -- the file keeps its size, header and every texture that was not given -- and regenerates the
mip levels of a texture whose image changed. Writing the images ``read`` returned gives the original
bytes back. ``params`` are what the plugin's texture source says about the file (see ``sources``).

Pixel formats live in ``pixels`` (one ``Codec`` each), the element walk in ``surface``, the
console tilings in ``gx2`` (Wii U) and ``tegra`` (Switch).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from PIL import Image


@dataclass
class Texture:
    """One texture of a file: its name there ("" when the file has one), image, pixel format, mip count."""

    name: str
    image: Image.Image
    pixel_format: str
    mipmaps: int = 1

    @property
    def size(self):
        """``(width, height)``; a lazy texture knows it without decoding."""
        return self.image.size


class LazyTexture(Texture):
    """A texture whose image decodes on first use: listing a container of hundreds stays cheap."""

    def __init__(self, name: str, decode, pixel_format: str, mipmaps: int, size):
        self.name, self.pixel_format, self.mipmaps = name, pixel_format, mipmaps
        self._decode, self._size, self._image = decode, tuple(size), None

    @property
    def image(self) -> Image.Image:
        if self._image is None:
            self._image = self._decode()
        return self._image

    @property
    def size(self):
        return self._size


def _tga():
    from core.texture_formats import tga
    return tga


def _sh2tex():
    from core.texture_formats import sh2tex
    return sh2tex


def _backends() -> Dict[str, Any]:
    from core.texture_formats import (bch, bfres, bntx, bti, cgfx, ctpk, ctrt, ctxb, ctxr, dmp, glyph_bits, l2d, ffta2_efx, flim, g1t, g4tx, gba, gim, gtx, imgc, j3d,
                                      jade,
                                      jade_jtx, m2, mt_tex, mibl, pcx, phyre, pmd_img, png, policenauts_pak, raw, rtex, shpg, sotn, stex, tilemap, tiles, tim, tim2, tpl, tpl_ctr, txtr, txtr_gx,
                                      vagrant, wilay, fr3)
    from core.texture_formats import dq9_spr, gmio, is_tex, pw_txp, sh3_tex, xenos, ztex
    from core.texture_formats import jimg, nlg_tex, ubiart_tex, layton_ds, layton_gfsp
    from core.texture_formats import xnb_texture, pvr
    from core.texture_formats import dds
    return {"dds": dds, "pvr": pvr, "xnb_texture": xnb_texture, "gmio": gmio, "ztex": ztex, "bti": bti, "bflim": flim, "ctpk": ctpk, "ctxb": ctxb, "tpl": tpl, "tpl_ctr": tpl_ctr, "bntx": bntx, "g1t": g1t, "g4tx": g4tx,
            "imgc": imgc, "j3d": j3d, "gba": gba, "gtx": gtx, "txtr": txtr, "gim": gim, "raw": raw, "tiles": tiles, "tilemap": tilemap,
            "txtr_gx": txtr_gx, "tim": tim, "tim2": tim2, "policenauts_pak": policenauts_pak,
            "vs_gim": vagrant.gim, "vs_hf1": vagrant.hf1, "vs_rle": vagrant.rle, "pcx": pcx, "m2": m2,
            "glyph_bits": glyph_bits, "bfres": bfres, "phyre": phyre, "is_tex": is_tex, "dq9_spr": dq9_spr, "jade": jade, "jade_jtx": jade_jtx, "shpg": shpg, "png": png, "sotn_blocks": sotn.blocks, "sotn_cmp": sotn.packed,
            "ffta2_efx": ffta2_efx, "mt_tex": mt_tex, "pmd_img": pmd_img, "dmp": dmp, "cgfx": cgfx, "stex": stex, "mibl": mibl, "wilay": wilay, "pw_txp": pw_txp, "ctrt": ctrt, "l2d": l2d, "bch": bch, "rtex": rtex, "ctxr": ctxr, "sh2tex": _sh2tex(), "tga": _tga(), "sh3_tex": sh3_tex, "nlg_tex": nlg_tex, "jimg": jimg, "ubiart_tex": ubiart_tex, "fr3": fr3, "xenos": xenos,
            "layton_bg": layton_ds.bg, "layton_ani": layton_ds.ani, "layton_arj": layton_ds.arj,
            "layton_limg": layton_ds.limg, "layton_cani": layton_ds.cani, "layton_gfsp": layton_gfsp}


# File name extension -> format, for files opened directly.
EXTENSIONS = {".bti": "bti", ".bflim": "bflim", ".bclim": "bflim", ".bntx": "bntx", ".ctpk": "ctpk", ".ctxb": "ctxb", ".tpl": "tpl", ".g1t": "g1t",
              ".xi": "imgc", ".bmd": "j3d", ".bdl": "j3d", ".gtx": "gtx", ".ncgr": "tiles", ".txtr": "txtr", ".gim": "gim", ".fcha": "gim",
              ".tim": "tim", ".tm2": "tim2", ".pcx": "pcx", ".psb": "m2", ".m2tex": "m2", ".g4tx": "g4tx", ".bfres": "bfres",
              ".jtex": "jade", ".jtx": "jade_jtx", ".gsh": "shpg", ".png": "png",
              ".bcres": "cgfx", ".bctex": "cgfx", ".ctt": "ctrt", ".l2d": "l2d", ".bch": "bch", ".rtx": "rtex",
              ".tex": "mt_tex", ".dmp": "dmp", ".stex": "stex",
              ".witex": "mibl", ".wilay": "wilay", ".txp": "pw_txp", ".ctxr": "ctxr", ".phyre": "phyre", ".ztex": "ztex", ".gmio": "gmio", ".fr3": "fr3",
              ".pvr": "pvr"}


def formats() -> List[str]:
    return list(_backends())


def _backend(fmt: str):
    try:
        return _backends()[fmt]
    except KeyError:
        raise ValueError(f"Texture format {fmt!r} is not supported ({', '.join(_backends())} are)") from None


def read(fmt: str, data: bytes, params: Optional[Dict[str, Any]] = None) -> List[Texture]:
    """The textures of a file."""
    return _backend(fmt).read(bytes(data), dict(params or {}))


def write(fmt: str, data: bytes, images: Dict[int, Image.Image], params: Optional[Dict[str, Any]] = None) -> bytes:
    """The file with the given textures replaced (same sizes)."""
    return _backend(fmt).write(bytes(data), images, dict(params or {}))


def detect(data: bytes, name: str = "") -> Optional[str]:
    """The format of a texture file, by its magic or else its file name."""
    for fmt, backend in _backends().items():
        probe = getattr(backend, "detect", None)
        if probe is not None and probe(data):
            return fmt
    import os
    return EXTENSIONS.get(os.path.splitext(name)[1].lower())
