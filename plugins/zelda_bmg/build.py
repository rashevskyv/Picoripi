"""Build targets of Twilight Princess GameCube: the disc image (``gc_iso``) and a Dusklight mod (``dusk_mod``).

The source folder is the project's ``files/res/Msgus`` in the unpacked disc. The translation folder holds the archives
that Picoripi saved, at the same relative paths (``bmgres1.arc``), and the Font Editor's fonts in ``../Fontus``. A
changed file replaces the disc's file of the same path; a file the disc does not hold is refused (see write_disc).

The original disc is never changed: ``unpack_sources`` records its path (plugins/common/disc_source.py) and the build
copies it through ``write_disc``. The Dusklight mod is a ``.dusk`` zip: ``mod.json`` and ``overlay/`` with each file at
its disc path, so the port reads the translation next to the user's own disc.

When the translation folder sits in a full copy of the disc's ``res`` folder (``.../res/Msgus``), every changed file
under ``res`` is built (logos, title screen, card icon), not only messages and fonts. A ``dusk_mod`` folder in the
project folder customises the mod: its ``mod.json`` keys replace the defaults (name, version, author, description),
and every other file in it goes into the mod at its relative path (``res/icon.png``, ``res/banner.png``).
"""
import json
import os
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from core.containers.gcm_writer import write_disc
from core.i18n import tr
from plugins.common.disc_source import disc_of_source, find_disc_root

Progress = Callable[[int, str], None]
Cancelled = Callable[[], bool]

GC_ISO_NAME = "Legend of Zelda, The - Twilight Princess (USA)_UA.iso"
DUSK_NAME = "Twilight Princess (UA).dusk"
DUSK_ID = "org.picoripi.zelda_tp_ua"
DISC_PREFIX = "files/"   # the unpacked tree's folder for the disc's file system; a Dusklight overlay path drops it


def changed_files(pairs: List[Tuple[Path, Path, str]]) -> Dict[str, bytes]:
    """{disc path: new bytes} for each translated file that differs from its source file.

    ``pairs`` holds (source folder, translation folder, disc folder). A translation folder that does not exist is
    skipped. A translated file the source folder does not hold is refused, so no file is added to the disc.
    """
    changes: Dict[str, bytes] = {}
    for source, translation, disc_folder in pairs:
        if not translation.is_dir():
            continue
        for path in sorted(translation.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(translation).as_posix()
            base = source / rel
            if not base.is_file():
                raise ValueError(tr("{0}: not on the disc (new files are not written)", f"{disc_folder}/{rel}"))
            if path.stat().st_size == base.stat().st_size and _same_bytes(path, base):
                continue
            changes[f"{disc_folder}/{rel}"] = path.read_bytes()
    return changes


def _same_bytes(first: Path, second: Path) -> bool:
    """True when two files of one size hold the same bytes; read in blocks, so a large archive is never held twice."""
    with open(first, "rb") as a, open(second, "rb") as b:
        while True:
            block = a.read(1 << 20)
            if block != b.read(1 << 20):
                return False
            if not block:
                return True


def _project_dir(output_dir: str) -> Path | None:
    """The project folder that holds the build folder (``<project>/build/<target>``): the first one with a .uiproj."""
    for folder in Path(output_dir).resolve().parents:
        if any(folder.glob("*.uiproj")):
            return folder
    return None


def _dusk_extras(output_dir: str) -> Tuple[Dict[str, object], Dict[str, bytes]]:
    """(mod.json keys, {bundle path: bytes}) from the project's ``dusk_mod`` folder; empty when it is absent."""
    project = _project_dir(output_dir)
    folder = project / "dusk_mod" if project else None
    if folder is None or not folder.is_dir():
        return {}, {}
    keys: Dict[str, object] = {}
    files: Dict[str, bytes] = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(folder).as_posix()
        if rel == "mod.json":
            keys = json.loads(path.read_text(encoding="utf-8"))
        elif not rel.startswith("overlay/"):
            files[rel] = path.read_bytes()
    return keys, files


def _gc_changes(source_dir: str, translation_dir: str) -> Tuple[Path, Dict[str, bytes]]:
    """(the disc image, {disc path: bytes}) of a GameCube source and its translation folders."""
    source, translation = Path(source_dir), Path(translation_dir)
    root = find_disc_root(source)
    prefix = source.relative_to(root).as_posix()             # files/res/Msgus
    if not prefix.startswith(DISC_PREFIX):   # a Dolphin "Extract Entire Disc" tree: the mark sits in the files root
        prefix = DISC_PREFIX + prefix
    res_prefix = Path(prefix).parent.as_posix()               # files/res
    if translation.parent.name.lower() == source.parent.name.lower():   # a full res copy: every changed file
        changes = changed_files([(source.parent, translation.parent, res_prefix)])
    else:
        changes = changed_files([
            (source, translation, prefix),
            (source.parent / "Fontus", translation.parent / "Fontus", res_prefix + "/Fontus"),
        ])
    return disc_of_source(root), changes


def build_gc_iso(source_dir: str, translation_dir: str, output_dir: str,
                 progress: Progress, is_cancelled: Cancelled) -> str:
    """Write the translated disc into ``output_dir`` and return its path. With no change the disc is copied as it is."""
    image, changes = _gc_changes(source_dir, translation_dir)
    out = Path(output_dir) / GC_ISO_NAME
    write_disc(image, out, changes, progress, is_cancelled)
    return str(out)


def _put(bundle: zipfile.ZipFile, name: str, data: bytes) -> None:
    """Add one file with a fixed date, so the same translation always gives the same .dusk bytes."""
    bundle.writestr(zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0)), data, compress_type=zipfile.ZIP_DEFLATED)


def build_dusk_mod(source_dir: str, translation_dir: str, output_dir: str,
                   progress: Progress, is_cancelled: Cancelled) -> str:
    """Write ``<output_dir>/Twilight Princess (UA).dusk`` and return its path. It needs the user's own disc."""
    _image, changes = _gc_changes(source_dir, translation_dir)
    if not changes:
        raise ValueError(tr("No translated file differs from the game: nothing to build."))
    keys, extras = _dusk_extras(output_dir)
    manifest = {
        "id": DUSK_ID,
        "name": "The Legend of Zelda: Twilight Princess (Ukrainian)",
        "version": "1.0.0",
        "author": "Picoripi",
        "description": "Ukrainian text and fonts. Needs the original USA disc image.",
        **keys,
    }
    out = Path(output_dir) / DUSK_NAME
    tmp = out.with_name(out.name + ".tmp")
    total = len(changes)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as bundle:
        _put(bundle, "mod.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
        for name, data in extras.items():
            _put(bundle, name, data)
        for index, (disc_path, data) in enumerate(sorted(changes.items())):
            if is_cancelled():
                break
            progress(100 * index // total, disc_path)
            overlay = disc_path[len(DISC_PREFIX):] if disc_path.startswith(DISC_PREFIX) else disc_path
            _put(bundle, "overlay/" + overlay, data)
    os.replace(tmp, out)
    progress(100, "")
    return str(out)
