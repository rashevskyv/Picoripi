"""The game's fonts and text textures must lie inside the project: check where they are, copy them in (no Qt).

A plugin names its fonts and textures with descriptors (``get_font_sources`` / ``get_texture_sources``). Each has
candidate paths relative to the project's source folder; a candidate may climb out with ``../``. ``check`` tells per
descriptor whether its files are ``inside`` the source folder, ``outside`` it (found, but not under it) or ``missing``.
``collect`` copies what is not inside into the source folder, at a candidate path that does not climb out, so the
descriptors resolve without ``../``. The translated counterpart of a file (the same relative path under the
translation folder of a search root) goes to the same relative path under the project's translation folder. The
plugin names where the game's own files can be found (``BaseGameRules.get_asset_search_roots``). Files are copied
whole and never overwritten by ``collect``; no archive is opened. Links and junctions are never followed under a
search root. The settings folders ``fonts_dir_path`` / ``orig_fonts_dir_path`` that point outside the project go to
``<project>/fonts/dir`` / ``fonts/orig``.

Given the search roots, ``check`` also finds a file of the project whose counterpart under a search root has other
bytes: the status ``differs`` (the project copy went stale, or was edited). ``update_from_roots`` overwrites those
project files, source and translated copies, from the search roots, atomically. Both read files: run them in a worker.
"""
from __future__ import annotations

import filecmp
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from core import data_location_choice as choice
from core.font_formats import sources as font_sources
from core.i18n import tr
from core.texture_formats import sources as texture_sources

INSIDE, OUTSIDE, MISSING, DIFFERS, LINKED = "inside", "outside", "missing", "differs", "linked"
NOT_IN_PROJECT = (OUTSIDE, MISSING, LINKED)     # LINKED: the project's file is a link, which a package does not carry
FONT, TEXTURE = "font", "texture"
SETTING_FOLDERS = {"fonts_dir_path": ("fonts", "dir"), "orig_fonts_dir_path": ("fonts", "orig")}
SearchRoot = Tuple[str, Optional[str]]          # (the game's files, their translated copy or None)


def _never() -> bool:
    return False


@dataclass
class Entry:
    """One line of the check: a descriptor, or a settings folder (``setting`` is its key)."""

    label: str
    kind: str                                   # FONT or TEXTURE
    status: str                                 # INSIDE, OUTSIDE, MISSING, DIFFERS or LINKED
    files: List[str] = field(default_factory=list)
    descriptor: Optional[Dict[str, Any]] = field(default=None, repr=False)
    setting: str = ""
    updates: List[Tuple[Path, Path]] = field(default_factory=list, repr=False)   # (game file, project file) of DIFFERS


@dataclass
class Report:
    copied: List[str] = field(default_factory=list)       # relative paths placed in the source folder
    missing: List[str] = field(default_factory=list)      # labels still not inside the project
    settings: Dict[str, str] = field(default_factory=dict)   # new values of settings the caller must save
    stopped: bool = False


def _under(path: Any, folder: Any) -> bool:
    try:
        return Path(path).resolve().is_relative_to(Path(folder).resolve())
    except (OSError, ValueError):
        return False


def _link_below(base: Path, path: Path) -> bool:
    """Some part of ``path`` below ``base`` (named as it was found, nothing resolved) is a link or a junction."""
    try:
        parts = path.relative_to(base).parts
    except ValueError:
        return False
    current = base
    for part in parts:
        current = current / part
        if choice.is_link(current):
            return True
    return False


def _plain_file(base: Path, path: Path) -> bool:
    """``path`` is a file below ``base`` and no part of it, from ``base`` down, is a link or a junction."""
    return not _link_below(base, path) and path.is_file() and path.is_relative_to(base)


def _is_same(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _differs(theirs: Path, mine: Path) -> bool:
    """Other bytes: the size is compared first, then the content. A file that cannot be read does not differ."""
    try:
        return not filecmp.cmp(theirs, mine, shallow=False)
    except OSError:
        return False


def _stale(files: Sequence[str], metadata: Mapping[str, Any], roots: Sequence[SearchRoot]) -> List[Tuple[Path, Path]]:
    """``(game file, project file)`` pairs whose bytes differ. The first search root that holds a file decides."""
    source_root = Path(str(metadata.get("source_path") or ""))
    translated = str(metadata.get("translation_path") or "")
    translation_root = Path(translated) if translated and metadata.get("is_directory_mode", True) else None
    out: List[Tuple[Path, Path]] = []
    for file in files:
        try:
            rel = Path(file).relative_to(source_root)
        except ValueError:
            continue
        for game, game_translated in roots:
            theirs = Path(game) / rel
            if not _plain_file(Path(game), theirs):
                continue
            if not _is_same(theirs, file) and _differs(theirs, Path(file)):
                out.append((theirs, Path(file)))
            if game_translated and translation_root is not None:
                their_copy, my_copy = Path(game_translated) / rel, translation_root / rel
                if _plain_file(Path(game_translated), their_copy) and not _is_same(their_copy, my_copy) and (
                        not my_copy.is_file() or _differs(their_copy, my_copy)):
                    out.append((their_copy, my_copy))
            break
    return out


def _scan(kind: str, descriptor: Mapping[str, Any], metadata: Mapping[str, Any],
          roots: Sequence[SearchRoot] = ()) -> Entry:
    module = font_sources if kind == FONT else texture_sources
    source_root = str(metadata.get("source_path") or "")
    label = str(descriptor.get("label") or descriptor.get("path") or "")
    try:
        matches = [src for src, _t in module._match_files(descriptor, source_root,
                                                          str(metadata.get("translation_path") or ""), True)]
    except (OSError, ValueError, TypeError):
        matches = []
    if not matches:
        return Entry(label, kind, MISSING, matches, dict(descriptor))
    if any(_link_below(Path(source_root), Path(m)) for m in matches):     # before "outside": a link points out
        return Entry(label, kind, LINKED, matches, dict(descriptor))
    if not all(_under(m, source_root) for m in matches):
        return Entry(label, kind, OUTSIDE, matches, dict(descriptor))
    updates = _stale(matches, metadata, roots)
    return Entry(label, kind, DIFFERS if updates else INSIDE, matches, dict(descriptor), updates=updates)


def _scan_setting(key: str, settings: Mapping[str, Any], project_dir: Any) -> Optional[Entry]:
    value = str(settings.get(key) or "").strip()
    if not value:
        return None
    label = tr("Fonts folder") if key == "fonts_dir_path" else tr("Original fonts folder")
    if not Path(value).is_dir():
        return Entry(label, FONT, MISSING, [value], setting=key)
    return Entry(label, FONT, INSIDE if project_dir and _under(value, project_dir) else OUTSIDE, [value], setting=key)


def check(fonts: Iterable[Mapping[str, Any]], textures: Iterable[Mapping[str, Any]], metadata: Mapping[str, Any],
          settings: Optional[Mapping[str, Any]] = None, project_dir: Any = None,
          search_roots: Sequence[SearchRoot] = ()) -> List[Entry]:
    """One entry per descriptor and per non-empty fonts folder setting. Globs folders; with ``search_roots`` it also
    compares the bytes of the files that lie inside with their counterparts (``differs``), so run it in a worker.

    A project that is a single file has no descriptor entries: its file is the font or texture file."""
    entries: List[Entry] = []
    if metadata.get("is_directory_mode", True) and metadata.get("source_path"):
        entries += [_scan(FONT, d, metadata, search_roots) for d in fonts or []]
        entries += [_scan(TEXTURE, d, metadata, search_roots) for d in textures or []]
    for key in SETTING_FOLDERS:
        entry = _scan_setting(key, settings or {}, project_dir)
        if entry is not None:
            entries.append(entry)
    return entries


def _patterns(descriptor: Mapping[str, Any]) -> List[str]:
    """Candidate paths of a descriptor that stay inside the source folder, braces expanded."""
    path = descriptor.get("path")
    items = [str(p) for p in path] if isinstance(path, (list, tuple)) else [str(path)] if path else []
    out = [single.replace("\\", "/") for item in items for single in texture_sources.expand_braces(item)]
    return [p for p in out if not os.path.isabs(p) and ".." not in p.split("/")]


def _extra_patterns(descriptor: Mapping[str, Any]) -> List[str]:
    """Other files a descriptor needs beside its main one: ``companion`` and the ``copies`` paths."""
    items = [descriptor.get("companion")] + [c.get("path") for c in descriptor.get("copies") or [] if isinstance(c, dict)]
    return [str(i).replace("\\", "/") for i in items if i and ".." not in str(i).replace("\\", "/").split("/")
            and not os.path.isabs(str(i))]


def _files_under(root: Path, pattern: str) -> List[Path]:
    """The files that match ``pattern`` under a search root; a linked file, or one behind a linked folder, is left out."""
    try:
        return sorted(p for p in root.glob(pattern) if _plain_file(root, p))
    except (OSError, ValueError, NotImplementedError):
        return []


def _counterpart(translated: Optional[str], rel: str) -> Optional[Path]:
    path = Path(translated) / rel if translated else None
    return path if path is not None and _plain_file(Path(translated), path) else None


def _outside_origins(entry: Entry, metadata: Mapping[str, Any]) -> List[Tuple[Path, Optional[Path], str]]:
    """Files found outside the source folder, with the relative path they get inside it (the ``../`` dropped)."""
    root, translated = str(metadata.get("source_path")), str(metadata.get("translation_path") or "")
    out = []
    for file in entry.files:
        if choice.is_link(file):
            continue
        parts = list(Path(os.path.normpath(os.path.relpath(file, root))).parts)
        while parts and parts[0] == "..":
            parts.pop(0)
        if not parts or ".." in parts or os.path.isabs(os.path.join(*parts)):
            continue
        rel = "/".join(parts)
        counterpart = Path(os.path.normpath(os.path.join(translated, os.path.relpath(file, root)))) if translated else None
        # Source and translation folders that are siblings reach one file through "../": that is no translated copy.
        if counterpart is not None and not (_under(counterpart, translated) and counterpart.is_file()
                                            and not choice.is_link(counterpart)):
            counterpart = None
        out.append((Path(file), counterpart, rel))
    return out


def _search_origins(entry: Entry, roots: Sequence[SearchRoot]) -> List[Tuple[Path, Optional[Path], str]]:
    """The files of a descriptor under the first search root that holds its main file, and their translated copies."""
    descriptor = entry.descriptor or {}
    for source, translated in roots:
        base = Path(source)
        if not base.is_dir():
            continue
        for pattern in _patterns(descriptor):
            found = _files_under(base, pattern)
            if not found:
                continue
            origins = [(p, _counterpart(translated, p.relative_to(base).as_posix()), p.relative_to(base).as_posix())
                       for p in found]
            for extra in _extra_patterns(descriptor):
                origins += [(p, _counterpart(translated, p.relative_to(base).as_posix()), p.relative_to(base).as_posix())
                            for p in _files_under(base, extra)]
            return origins
    return []


def _place(origin: Tuple[Path, Optional[Path], str], source_root: Path, translation_root: Optional[Path],
           report: Report) -> None:
    src, translated, rel = origin
    target = source_root / rel
    if not _under(target, source_root):
        return
    if choice.copy_file_missing(src, target):
        report.copied.append(rel)
    if translated is not None and translation_root is not None and _under(translation_root / rel, translation_root):
        choice.copy_file_missing(translated, translation_root / rel)


def collect(entries: Sequence[Entry], metadata: Mapping[str, Any], search_roots: Sequence[SearchRoot],
            project_dir: Any = None, cancelled: Callable[[], bool] = _never) -> Report:
    """Copy the files of every entry that is not inside the project into it; return what was done.

    A file found outside the source folder is copied from where it is; a missing one is looked for under the search
    roots (the same relative candidate path, a glob in its last part). Nothing is overwritten. ``report.settings``
    holds the new value of each fonts folder setting that was copied into ``<project>/fonts``."""
    report = Report()
    source_root = Path(str(metadata.get("source_path") or ""))
    translated = str(metadata.get("translation_path") or "")
    translation_root = Path(translated) if translated and metadata.get("is_directory_mode", True) else None
    for entry in entries:
        if entry.status in (INSIDE, DIFFERS, LINKED):            # a file that is there is never overwritten here
            continue
        if cancelled():
            report.stopped = True
            break
        if entry.setting:
            if entry.status == OUTSIDE and project_dir:
                target = Path(project_dir).joinpath(*SETTING_FOLDERS[entry.setting])
                try:
                    result = choice.copy_missing(Path(entry.files[0]), target, cancelled)
                except ValueError:                  # the project lies inside that folder: it cannot be copied
                    continue
                report.stopped = result.stopped
                if not result.stopped:
                    report.settings[entry.setting] = str(target)
            continue
        if not source_root.is_dir():
            continue
        origins = (_outside_origins(entry, metadata) if entry.status == OUTSIDE else []) or _search_origins(entry, search_roots)
        for origin in origins:
            if cancelled():
                report.stopped = True
                break
            _place(origin, source_root, translation_root, report)
        if report.stopped:
            break
    after = {e.label: e for e in check([e.descriptor for e in entries if e.kind == FONT and e.descriptor],
                                       [e.descriptor for e in entries if e.kind == TEXTURE and e.descriptor],
                                       metadata, None)}
    report.missing = [e.label for e in entries if e.setting == "" and after.get(e.label, e).status != INSIDE]
    report.missing += [e.label for e in entries if e.setting and e.setting not in report.settings and e.status != INSIDE]
    return report


def update_from_roots(entries: Sequence[Entry], cancelled: Callable[[], bool] = _never) -> Report:
    """Overwrite the project's files of every ``differs`` entry (source and translated copies) with the game's files.

    Each file goes through a temporary name and a rename, so a stop or an error leaves the old file whole."""
    report = Report()
    done = set()
    for entry in entries:
        for theirs, mine in entry.updates if entry.status == DIFFERS else ():
            if mine in done:
                continue
            if cancelled():
                report.stopped = True
                return report
            choice.copy_file_over(theirs, mine)
            done.add(mine)
            report.copied.append(mine.name)
    return report


def roots_in_folder(folder: Any) -> List[SearchRoot]:
    """Search roots for a folder the user picked: the folder itself, and each subfolder that has a ``source`` folder
    (a game family folder keeps one per version, each with a sibling ``translation`` folder)."""
    base = Path(folder)
    roots: List[SearchRoot] = [(str(base), None)]
    try:
        children = sorted(p for p in base.iterdir() if p.is_dir() and (p / "source").is_dir())
    except OSError:
        return roots
    for child in children:
        translated = child / "translation"
        roots.append((str(child / "source"), str(translated) if translated.is_dir() else None))
    return roots


def missing_text(entries: Sequence[Entry], shown: int = 3) -> str:
    """``3 of the game's fonts or textures are not in the project: A, B, C and 1 more``; empty when none is missing."""
    labels = [e.label for e in entries if e.status in NOT_IN_PROJECT]
    if not labels:
        return ""
    head = ", ".join(labels[:shown])
    more = tr(" and {count} more").format(count=len(labels) - shown) if len(labels) > shown else ""
    return tr("{count} fonts or textures of the game are not in the project: {names}{more}.").format(
        count=len(labels), names=head, more=more)
