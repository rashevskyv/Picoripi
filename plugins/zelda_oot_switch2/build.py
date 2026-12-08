"""Build of Ocarina of Time (Nintendo Switch 2): a new ``.nup`` with the Ukrainian text in the Russian slot.

Switch 2 has no mod loader yet, so the build writes a whole package (``nup.write``): the original from the unpack's
source mark, with ``romfs/Mals/EUru.*.sarc.zs`` replaced and any edited font of ``romfs/Font2``. The project's
The game reserves memory for a file from its resource size table and refuses a file that outgrew its entry (the
text then shows as MsgNotFound), so the build also raises the entries of the files it replaces. The project's
blocks are the English slot (``USen``); a message whose translation differs from the English goes into the same
message of the Russian archive (same members, labels and order in every slot), every other message keeps its
Russian text. The Russian slot uses the ClarimoUDPE fonts, which hold Є І Ї Ґ.

Hookshot, the game recompiled for Windows, reads the same files: ``build_hookshot`` writes only the changed ones
into a ``romfs`` folder, and a launcher starts Hookshot with that folder over the game's own (``HOS_FS_OVERLAY``)
in the Russian slot (``HOS_LANGUAGE=ru``), so the Hookshot game folder and its ``language.txt`` stay as they are.
The launcher also keeps Hookshot itself up to date: ``hookshot_update.ps1`` rebuilds it when a newer release is out.
Longshot, another Windows recompilation, unpacks the package once into its own ``romfs`` folder, so the package
build also writes the changed files there (``update_longshot``) for each Longshot build made from this package.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import shutil
from pathlib import Path
from typing import Callable, Dict, Optional

from core.containers import sarc
from core.i18n import tr
from plugins.common.disc_source import disc_of_source, find_disc_root
from plugins.common.msbt import Msbt
from plugins.zelda_totk.restbl import Restbl, grown_like
from plugins.zelda_totk.tags import to_editor
from utils.atomic_io import atomic_write_bytes

from . import nup
from .config import BUILD_TARGET, DICTIONARY_PACK, TARGET_LANGUAGE, TEXT_ARCHIVE_PREFIX

RESOURCE_TABLE = "romfs/System/Resource/ResourceSizeTable.Product."
FONT_FOLDER = "Font2"   # a font edit lands in ``<translation>/../Font2``, the mirror of the source's ``../Font2``
MIRRORED_FOLDERS = (FONT_FOLDER, "UI")   # font and texture edits: ``<translation>/../<folder>`` mirrors ``romfs/<folder>``


def graft(english_raw: bytes, translated_raw: bytes, russian_raw: bytes) -> Optional[bytes]:
    """The Russian archive with every translated message of the English one put in; None when none is translated."""
    english, translated, russian = (sarc.SarcContainer(raw) for raw in (english_raw, translated_raw, russian_raw))
    changed = False
    for member in translated.list_files():
        if not member.endswith(".msbt"):
            continue
        source, target, slot = (Msbt(archive.read_file(member)) for archive in (english, translated, russian))
        if not len(source.messages) == len(target.messages) == len(slot.messages):
            raise ValueError(tr("{0}: the number of messages changed; only the text may change", member))
        messages = [new if to_editor(new, target.little) != to_editor(old, source.little) else kept
                    for old, new, kept in zip(source.messages, target.messages, slot.messages)]
        if any(message is not kept for message, kept in zip(messages, slot.messages)):
            russian.write_file(member, slot.build(messages))
            changed = True
    return russian.pack() if changed else None


def changes_of(root: Path, source_dir: str, translation_dir: str) -> Dict[str, bytes]:
    """``{path in the package: new bytes}`` for the translated text archives and the edited fonts and textures."""
    source = Path(source_dir)
    source_rel = source.resolve().relative_to(root.resolve()).as_posix()
    changes: Dict[str, bytes] = {}
    archives = sorted(Path(translation_dir).glob(f"{TEXT_ARCHIVE_PREFIX}*.sarc.zs"))
    if archives:
        sarc.add_dictionary_pack((root / DICTIONARY_PACK).read_bytes())
    for archive in archives:
        slot_name = f"{TARGET_LANGUAGE}.{archive.name.split('.', 1)[1]}"
        data = graft((source / archive.name).read_bytes(), archive.read_bytes(), (source / slot_name).read_bytes())
        if data is not None:
            changes[f"{source_rel}/{slot_name}"] = data
    for folder in MIRRORED_FOLDERS:
        mirror = Path(translation_dir).parent / folder
        for path in sorted(mirror.rglob("*")) if mirror.is_dir() else ():
            if path.is_file():
                rel = path.relative_to(mirror).as_posix()
                changes[posixpath.normpath(f"{source_rel}/../{folder}/{rel}")] = path.read_bytes()
    return changes


def size_table(image: Path, changes: Dict[str, bytes]) -> Dict[str, bytes]:
    """``{table path: new bytes}``: the package's resource size table with an entry raised for every changed file
    that outgrew it; empty when no entry needs it."""
    with open(image, "rb") as stream:
        package = nup.Nup(stream)
        by_path = {entry.path: entry for entry in package.entries}
        tables = sorted(path for path in by_path if path.startswith(RESOURCE_TABLE) and path.endswith(".rsizetable.zs"))
        if not tables:
            return {}
        if DICTIONARY_PACK in by_path:
            sarc.add_dictionary_pack(package.read(by_path[DICTIONARY_PACK]))
        data, dict_id = sarc.decompress(package.read(by_path[tables[-1]]))
        table = Restbl(data)
        for path, new in changes.items():
            key = path.removeprefix("romfs/").removesuffix(".zs")
            entry = table.size(key)
            if entry is not None and path in by_path:
                table.set_size(key, grown_like(entry, _size(package.read(by_path[path])), _size(new)))
    built = table.build()
    return {} if built == data else {tables[-1]: sarc.compress(built, dict_id)}


def _size(data: bytes) -> int:
    """The size of a file the way the game loads it: a zstd frame decompressed."""
    return len(sarc.decompress(data)[0]) if data[:4] == sarc.ZSTD_MAGIC else len(data)


def _translated(source_dir: str, translation_dir: str):
    """``(the source package, {path in the package: new bytes})`` with the size table raised to fit."""
    root = find_disc_root(source_dir)
    image = disc_of_source(root)
    changes = changes_of(root, source_dir, translation_dir)
    if not changes:
        raise ValueError(tr("The translation has no translated text yet; nothing to build."))
    changes.update(size_table(image, changes))
    return image, changes


HOOKSHOT_LAUNCHER = "Hookshot UA.bat"
_LAUNCHER = """@echo off
rem Starts Hookshot with the Ukrainian translation. Copy this file next to hookshot.exe once.
set "HOS_FS_OVERLAY={romfs}"
set "HOS_LANGUAGE=ru"
powershell -NoProfile -ExecutionPolicy Bypass -File "{updater}" -Game "%~dp0." -Nup "{nup}" -Original "{original}"
start "" /d "%~dp0" "%~dp0hookshot.exe"
"""
UPDATER = "hookshot_update.ps1"   # rebuilds Hookshot itself when a newer release is out (the launcher runs it first)


def build_hookshot(source_dir: str, translation_dir: str, output_dir: str, final_dir: str) -> str:
    """The changed game files in ``output_dir/romfs`` and the launcher; returns the launcher's path.

    ``final_dir`` is where ``output_dir`` ends up (the launcher names the folder there). The launcher first runs
    the updater, which rebuilds Hookshot from the translated package of the ``nup`` target (or the original).
    """
    image, changes = _translated(source_dir, translation_dir)
    romfs = Path(output_dir) / "romfs"
    for path, data in changes.items():
        target = romfs / path.removeprefix("romfs/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    launcher = Path(output_dir) / HOOKSHOT_LAUNCHER
    shutil.copyfile(Path(__file__).with_name(UPDATER), Path(output_dir) / UPDATER)
    final = Path(final_dir)
    launcher.write_text(_LAUNCHER.format(romfs=final / "romfs", updater=final / UPDATER, original=image,
                                         nup=final.parent / BUILD_TARGET / f"{image.stem} (UA).nup"),
                        encoding="ascii", newline="\r\n")
    return str(launcher)


def build_nup(source_dir: str, translation_dir: str, output_dir: str,
              progress: Callable[[int, str], None], is_cancelled: Callable[[], bool],
              previous_dir: Optional[str] = None, longshot_dirs=()) -> Optional[str]:
    """Write the translated package into ``output_dir`` and return its path (None when cancelled).

    When ``previous_dir`` holds the package an earlier build made from the same disc, that package moves into
    ``output_dir`` and is updated in place (seconds instead of a copy of the whole disc).
    """
    image, changes = _translated(source_dir, translation_dir)
    name = f"{image.stem} (UA).nup"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    previous = Path(previous_dir) / name if previous_dir else None
    if previous is not None and nup.is_update_of(image, previous):
        target = Path(output_dir) / name
        record = previous.with_name(previous.name + nup.SOURCE_RECORD)
        os.replace(record, target.with_name(record.name))
        os.replace(previous, target)
        result = nup.update(image, target, changes, progress)
    else:
        need = image.stat().st_size + sum(len(data) for data in changes.values())
        free = shutil.disk_usage(output_dir).free
        if free < need:
            raise ValueError(tr("Not enough free space on {0}: the package needs {1} MB, and {2} MB is free.",
                                output_dir, str(-(-need // 2**20)), str(free // 2**20)))
        result = nup.write(image, Path(output_dir) / name, changes, progress, is_cancelled)
    if result and previous_dir and longshot_dirs:
        update_longshot(longshot_dirs, Path(previous_dir) / name, Path(result).stat().st_size, changes)
    return result


LONGSHOT_MARK = ".longshot_romfs"   # "unpacked by this builder: <package name> <package size>"


def update_longshot(data_dirs, package: Path, size: int, changes: Dict[str, bytes]) -> list:
    """Write the changed files into every Longshot build made from ``package``; returns their folders.

    Longshot (Ocarina of Time recompiled for Windows) unpacks the package once into ``<build>/romfs`` and reads
    the files from there; its launcher lists the builds and their package in ``<data dir>/builds.json``. The mark
    gets the new package size, so the launcher sees its romfs as made from this package.
    """
    done = []
    for data_dir in data_dirs:
        try:
            builds = json.loads((Path(data_dir) / "builds.json").read_text(encoding="utf-8")).get("builds") or []
        except (OSError, ValueError):
            continue
        for entry in builds:
            folder = Path(entry.get("folder") or "")
            if not entry.get("nup") or Path(entry["nup"]).resolve() != package.resolve() \
                    or not (folder / "romfs").is_dir():
                continue
            # ponytail: a file whose edit was undone keeps its old translated copy until Longshot unpacks again
            for path, data in changes.items():
                atomic_write_bytes(folder / "romfs" / path.removeprefix("romfs/"), data)
            mark = folder / LONGSHOT_MARK
            if mark.is_file():
                text = mark.read_text(encoding="utf-8")
                if package.name in text:
                    atomic_write_bytes(mark, re.sub(r"\d+(\s*)$", rf"{size}\g<1>", text).encode("utf-8"))
            done.append(str(folder))
    return done
