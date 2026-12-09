"""The access package of a shared translation: the owner's export and the member's import (no Qt).

A zip built from an explicit allow-list, never a folder copy: ``manifest.json``, ``source/**``, ``translation/**``,
``fonts/**``, ``textures/**``, ``glossary/**``, ``settings.json`` (named, type-checked settings only) and
``base.json``. Neither ``project_settings.json`` nor the ``.uiproj`` file goes in: they hold API keys, external
tools and absolute paths. Every folder walk skips such files by name, links and junctions, and a walked folder that
holds the project folder is refused. The import validates every entry name and size, refuses a stale package,
unpacks into a new empty folder and creates the member's project through ``ProjectManager.create_new_project``
(it never copies a ``.uiproj``).
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from core.collab.repo import store
from core.collab.repo.rows import _DEVICE_NAMES, Cancelled, RepoError, never
from core.data_location_choice import is_link
from core.glossary import series
from core.i18n import tr
from core.project_manager import ProjectManager
from utils.atomic_io import atomic_write_json
from utils.constants import plugins_root

FORMAT = store.FORMAT
MAX_BYTES = 4 * 1024 ** 3
MAX_ENTRIES = 200_000
TOP_FILES = ("manifest.json", "settings.json", "base.json")
TOP_DIRS = ("source", "translation", "fonts", "textures", "glossary")
# "*.part": the temporary name of a copy (``core.data_location_choice.copy_file_missing``) that was killed half-way.
_SKIP_FILES = ("project_settings.json", "issues_cache.json", "*.uiproj", "*.bak*", ".*", "*.part")
_SKIP_DIRS = ("collab", ".*")
_SUPERSCRIPTS = str.maketrans("¹²³", "123")      # Windows treats COM¹ as COM1
_PLUGIN = re.compile(r"[A-Za-z0-9_]+")
_SERIES = re.compile(r"glossary/series/\d{1,3}\.json")
_METADATA_KEY = re.compile(r"\((\d{1,6}), (\d{1,6})\)")
# A value that is a path, a URL, or text a loader would expand (``$VAR``, ``%VAR%``) never enters a package.
_UNSAFE = re.compile(r"[A-Za-z]:[\\/]|\\\\|//|file:|%\w+%|\$|^[/~]", re.IGNORECASE)


def _text(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 10_000


def _flag(value: Any) -> bool:
    return isinstance(value, bool)


def _number(value: Any) -> bool:
    return type(value) is int and 0 <= value <= 100_000


def _file_name(value: Any) -> bool:
    return _text(value) and not any(c in value for c in "/\\:") and ".." not in value


def _mapping(item: Callable[[Any], bool]) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, dict) and all(_text(k) and item(v) for k, v in value.items())


def _tags(value: Any) -> bool:
    return isinstance(value, dict) and all(
        _text(k) and isinstance(v, list) and all(_text(i) or (isinstance(i, list) and all(_text(j) for j in i))
                                                for i in v) for k, v in value.items())


# The only project settings that enter a package, each with the type its loader expects. Display and check
# settings of the editor, plus ``block_names`` (the names that make the row keys of both sides equal). Everything
# else stays home: translation_config (AI provider and key), external_tools, bookmarks, history, window state,
# every path, and ``default_tag_mappings`` (saving it writes the plugin's per-user ``aliases.json``, which would
# change the member's other projects of that plugin).
_SETTINGS: Dict[str, Callable[[Any], bool]] = {
    "block_names": _mapping(_text), "context_menu_tags": _tags,
    "autofix_enabled": _mapping(_flag), "detection_enabled": _mapping(_flag),
    "align_sentences_to_original_pages": _flag, "prevent_empty_lines_in_autofix": _flag,
    "spellchecker_language": lambda v: v is None or _text(v),
    "game_dialog_max_width_pixels": _number, "line_width_warning_threshold_pixels": _number, "lines_per_page": _number,
    "default_font_file": _file_name, "newline_display_symbol": _text, "newline_css": _text, "tag_css": _text,
    "tag_color_rgba": _text, "tag_bold": _flag, "tag_italic": _flag, "tag_underline": _flag,
    "newline_color_rgba": _text, "newline_bold": _flag, "newline_italic": _flag, "newline_underline": _flag,
    "show_multiple_spaces_as_dots": _flag, "space_dot_color_hex": _text, "preview_wrap_lines": _flag,
    "editors_wrap_lines": _flag, "use_per_window_layouts": _flag,
}
SETTINGS_KEYS = (*_SETTINGS, "string_metadata")


@dataclass
class Imported:
    project_dir: Path
    project_file: Path          # project.uiproj: open it like any project
    revision: int
    name: str
    plugin: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)      # the new project's metadata and settings, for a check
    settings: Dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------ settings

def _unsafe(value: Any) -> bool:
    if isinstance(value, str):
        return _UNSAFE.search(value) is not None
    if isinstance(value, dict):
        return any(_unsafe(k) or _unsafe(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_unsafe(v) for v in value)
    return False


def _string_metadata(value: Any) -> Dict[str, Dict[str, Any]]:
    """Per-row ``font_file`` and ``width`` overrides (they change what the width checks report); nothing else."""
    out: Dict[str, Dict[str, Any]] = {}
    for key, meta in (value.items() if isinstance(value, dict) else ()):
        if not (_text(key) and _METADATA_KEY.fullmatch(key) and isinstance(meta, dict)):
            continue
        kept = {k: meta[k] for k, valid in (("font_file", _file_name), ("width", _number)) if k in meta and valid(meta[k])}
        if kept:
            out[key] = kept
    return out


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def project_settings(project: Any, project_dir: Any) -> Dict[str, Any]:
    """The project's settings (``.uiproj`` metadata, then ``project_settings.json``), unfiltered. Never export this."""
    merged: Dict[str, Any] = {}
    meta = project.metadata.get("settings")
    if isinstance(meta, dict):
        merged.update(meta)
    data = _read_json(Path(project_dir) / "project_settings.json")
    if isinstance(data, dict):
        merged.update(data)
    return merged


def allowed_settings(settings: Mapping[str, Any]) -> Dict[str, Any]:
    """The listed keys whose value has the right type and holds no path or expandable text.

    ``block_names`` is the exception: both sides need the same ones, so a bad value refuses instead of dropping."""
    out = {k: settings[k] for k, valid in _SETTINGS.items() if k in settings and valid(settings[k]) and not _unsafe(settings[k])}
    if "block_names" in settings and "block_names" not in out:
        raise RepoError(tr("The block names cannot be shared: one of them looks like a path or has a wrong type."))
    metadata = _string_metadata(settings.get("string_metadata"))
    if metadata and not _unsafe(metadata):
        out["string_metadata"] = metadata
    return out


# ------------------------------------------------------------------ export

_is_link = is_link


def _skipped(name: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(name.lower(), pattern) for pattern in patterns)


def _inside(root: Path, project_dir: Path) -> bool:
    """``root`` is the project folder or holds it."""
    return root == project_dir or root in project_dir.parents


def _file(name: str, path: Path) -> List[Tuple[str, Path]]:
    return [(name, path)] if path.is_file() and not _is_link(path) else []


def _tree(prefix: str, root: Any, project_dir: Path) -> List[Tuple[str, Path]]:
    """``(archive name, file)`` for a file or for every file under a folder.

    A walk skips links, junctions and the files that hold secrets or local state, whatever folder it walks."""
    if not root:
        return []
    path = Path(root)
    if _is_link(path):
        raise RepoError(tr("The folder '{folder}' is a link; a package does not follow links.").format(folder=path))
    if path.is_file():
        return [] if _skipped(path.name, _SKIP_FILES) else [(f"{prefix}/{path.name}", path)]
    if not path.is_dir():
        return []
    local_state = (project_dir / "collab").resolve()          # holds the absolute path of the repo folder
    if path.resolve() == local_state or local_state in path.resolve().parents:
        raise RepoError(tr("The folder '{folder}' holds local state and cannot go into a package.").format(folder=path))
    if _skipped(path.name, _SKIP_DIRS):                       # the walk skips such folders; the root is no exception
        return []
    if _inside(path.resolve(), project_dir.resolve()):
        raise RepoError(tr("The folder '{folder}' is the project folder or holds it, so it cannot go into a package.")
                        .format(folder=path))
    out = []
    for folder, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if not _skipped(d, _SKIP_DIRS) and not _is_link(os.path.join(folder, d)))
        for name in sorted(files):
            file = Path(folder) / name
            if not _skipped(name, _SKIP_FILES) and not _is_link(file):
                out.append((f"{prefix}/{file.relative_to(path).as_posix()}", file))
    return out


def _glossaries(project: Any, project_dir: Path) -> List[Tuple[str, Path]]:
    """The project glossary the app would pick, and the series glossaries the project uses, nearest first."""
    newest = series.newest_glossary_in(project_dir)
    out = _file(f"glossary/{newest.name}", newest) if newest else []
    for i, path in enumerate(p for p in series.series_chain(project, project_dir) if p.suffix.lower() == ".json"):
        out += _file(f"glossary/series/{i}.json", path)
    return out


def _entries(project: Any, project_dir: Path, settings: Mapping[str, Any]) -> List[Tuple[str, Path]]:
    meta = project.metadata
    out = _tree("source", meta.get("source_path"), project_dir) + _tree("translation", meta.get("translation_path"), project_dir)
    out += _tree("fonts/dir", settings.get("fonts_dir_path"), project_dir)
    out += _tree("fonts/orig", settings.get("orig_fonts_dir_path"), project_dir)
    out += _tree("fonts/font_maps", project_dir / "font_maps", project_dir)
    out += _file("fonts/translation_map.json", project_dir / "translation_map.json")
    out += _file("textures/status.json", project_dir / "textures" / "status.json")
    out += _glossaries(project, project_dir)
    return out


def _check_limits(texts: Mapping[str, str], entries: Sequence[Tuple[str, Path]]) -> None:
    """The caps ``import_package`` applies: refuse a package no member could import."""
    try:
        size = sum(len(t.encode("utf-8")) for t in texts.values()) + sum(file.stat().st_size for _n, file in entries)
    except OSError as exc:
        raise RepoError(tr("A file of the package cannot be read: {error}").format(error=exc)) from None
    if len(texts) + len(entries) > MAX_ENTRIES or size > MAX_BYTES:
        raise RepoError(tr("The package would be too large for members to import ({count} files, {size} GB). "
                           "Take big files out of the source, translation or fonts folders.").format(
            count=len(texts) + len(entries), size=f"{size / 1024 ** 3:.1f}"))


def export_package(target: Any, project: Any, project_dir: Any, collab: Mapping[str, Any], base: store.Base,
                   cancelled: Callable[[], bool] = never) -> Path:
    """Write the access package to ``target`` (a ``.zip``), atomically; nothing is left behind on an error or cancel.

    ``collab`` is what ``store.read_collab`` returns (project, source_fingerprint, revision, repos). The game's fonts
    and textures go in with the source folder (``core.project_assets`` puts them there). A folder that is the project
    folder or holds it is refused.
    """
    target = Path(target)
    project_dir = Path(project_dir)
    settings = project_settings(project, project_dir)
    entries = _entries(project, project_dir, settings)     # refuses before anything is written
    manifest = {"format": FORMAT, "project": {k: collab["project"].get(k) for k in ("id", "name", "plugin")},
                "source_fingerprint": collab["source_fingerprint"], "revision": collab["revision"],
                "repos": collab["repos"], "is_directory_mode": bool(project.metadata.get("is_directory_mode", True)),
                "created": datetime.now().isoformat(timespec="seconds")}
    parts = {"manifest.json": manifest, "settings.json": {"format": FORMAT, **allowed_settings(settings)},
             "base.json": {"format": FORMAT, "revision": base.revision, "files": base.files}}
    texts = {name: json.dumps(data, ensure_ascii=False, indent=1) for name, data in parts.items()}
    _check_limits(texts, entries)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=str(target.parent), prefix=target.name + ".", suffix=".tmp")
    os.close(handle)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, text in texts.items():
                archive.writestr(name, text)
            for name, file in entries:
                if cancelled():
                    raise Cancelled(tr("Export cancelled."))
                archive.write(file, name)
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return target


# ------------------------------------------------------------------ import

def _forbidden(name: str) -> RepoError:
    return RepoError(tr("The package holds an entry that is not allowed: {name}").format(name=name))


def _check_name(info: zipfile.ZipInfo) -> None:
    name = info.filename
    parts = name.rstrip("/").split("/")
    if ("\\" in name or ":" in name or any(p in ("", ".", "..") or p[-1] in ". " for p in parts)
            or any(p.split(".")[0].strip().upper().translate(_SUPERSCRIPTS) in _DEVICE_NAMES for p in parts)
            or stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK):
        raise _forbidden(name)
    if parts[0] in TOP_DIRS:
        if len(parts) == 1 and not info.is_dir():
            raise _forbidden(name)
        if name.startswith("glossary/series/") and not info.is_dir() and not _SERIES.fullmatch(name):
            raise _forbidden(name)
    elif not (len(parts) == 1 and parts[0] in TOP_FILES and not info.is_dir()):
        raise _forbidden(name)


def _check_archive(infos: Sequence[zipfile.ZipInfo]) -> None:
    if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_BYTES:
        raise RepoError(tr("The package is too large to import."))
    seen = set()
    for info in infos:
        _check_name(info)
        folded = info.filename.rstrip("/").casefold()
        if folded in seen:
            raise _forbidden(info.filename)
        seen.add(folded)


def _destination(name: str) -> str:
    if name.startswith("fonts/font_maps/"):
        return name[len("fonts/"):]
    if name == "fonts/translation_map.json":
        return "translation_map.json"
    if name in ("glossary/glossary.json", "glossary/glossary.md"):
        return name[len("glossary/"):]
    return name


def _member_json(archive: zipfile.ZipFile, name: str) -> Dict[str, Any]:
    try:
        with archive.open(name) as member:
            raw = member.read(store.MAX_INBOX_BYTES + 1)         # the header size may lie: cap what is read
        if len(raw) > store.MAX_INBOX_BYTES:
            raise RepoError(tr("{name} in the package is too large.").format(name=name))
        data = json.loads(raw.decode("utf-8"))
    except KeyError:
        raise RepoError(tr("The package has no {name}.").format(name=name)) from None
    except (ValueError, RecursionError, zipfile.BadZipFile):
        raise RepoError(tr("{name} in the package cannot be read.").format(name=name)) from None
    if not isinstance(data, dict) or type(data.get("format")) is not int or data["format"] != FORMAT:
        raise RepoError(tr("{name} in the package has another format; this version of Picoripi reads format {expected}.")
                        .format(name=name, expected=FORMAT))
    return data


def _manifest(archive: zipfile.ZipFile) -> Dict[str, Any]:
    data = _member_json(archive, "manifest.json")
    project = data.get("project")
    ok = (isinstance(project, dict) and isinstance(project.get("name"), str) and 0 < len(project["name"]) <= 200
          and isinstance(project.get("plugin"), str) and _PLUGIN.fullmatch(project["plugin"]) is not None
          and isinstance(data.get("source_fingerprint"), str) and type(data.get("revision")) is int
          and 0 <= data["revision"] < 10 ** 9)
    if not ok:
        raise RepoError(tr("{name} in the package is damaged.").format(name="manifest.json"))
    if not (plugins_root() / project["plugin"]).is_dir():
        raise RepoError(tr("This package is for the game plugin '{plugin}', which this Picoripi does not have.")
                        .format(plugin=project["plugin"]))
    return data


def _clear(target: Path, existed: bool) -> None:
    """Remove what the import made. ``target`` was empty or absent, so everything in it is ours."""
    if not existed:
        shutil.rmtree(target, ignore_errors=True)
        return
    for child in target.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            child.unlink(missing_ok=True)


def _unpack(archive: zipfile.ZipFile, target: Path, cancelled: Callable[[], bool]) -> None:
    root = target.resolve()
    written = 0
    for info in archive.infolist():
        if cancelled():
            raise Cancelled(tr("Import cancelled."))
        if info.filename in TOP_FILES:
            continue
        dest = (target / _destination(info.filename)).resolve()
        if not dest.is_relative_to(root):
            raise _forbidden(info.filename)
        if info.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as source, open(dest, "wb") as out:
            while chunk := source.read(1 << 20):
                written += len(chunk)
                if written > MAX_BYTES:                 # the header sizes may lie
                    raise RepoError(tr("The package is too large to import."))
                out.write(chunk)


def _only_file(folder: Path) -> Optional[Path]:
    files = sorted(p for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []
    return files[0] if files else None


def _create_project(archive: zipfile.ZipFile, manifest: Dict[str, Any], target: Path, repo: Any, login: str) -> Imported:
    project = manifest["project"]
    directory_mode = bool(manifest.get("is_directory_mode", True))
    source = target / "source" if directory_mode else _only_file(target / "source")
    translation: Optional[Path] = target / "translation"
    if directory_mode:
        translation.mkdir(parents=True, exist_ok=True)
        if _only_file(source) is None:
            source = None
    else:
        translation = _only_file(translation)
    if source is None:
        raise RepoError(tr("The package holds no source files."))
    manager = ProjectManager()
    if not manager.create_new_project(target, project["name"], project["plugin"], source_path=str(source),
                                      translation_path=str(translation) if translation else None,
                                      is_directory_mode=directory_mode):
        raise RepoError(tr("The project could not be created."))
    settings = allowed_settings(_member_json(archive, "settings.json"))
    for key, folder in (("fonts_dir_path", target / "fonts" / "dir"), ("orig_fonts_dir_path", target / "fonts" / "orig")):
        if folder.is_dir():
            settings[key] = str(folder)
    atomic_write_json(target / "project_settings.json", settings, indent=4, ensure_ascii=False)
    manager.project.metadata["settings"] = {k: v for k, v in settings.items() if k in manager.PROJECT_SETTINGS}
    linked = sorted((p for p in (target / "glossary" / "series").glob("*.json")
                     if p.is_file() and p.stem.isascii() and p.stem.isdecimal()), key=lambda p: int(p.stem))
    if linked:                                          # the unpacked copies, not the folders above the project
        series.set_series_links(manager.project, linked)
        manager.project.metadata[series.AUTO_KEY] = False
    if not manager.save():
        raise RepoError(tr("The project could not be created."))
    base = _member_json(archive, "base.json")
    store.write_base(target, store.Base(base.get("revision", 0), base.get("files") or {}))
    store.read_base(target)                      # the shape check of the store
    store.write_config(target, str(repo), login)
    return Imported(target, Path(manager.project_file_path), manifest["revision"], project["name"], project["plugin"],
                    dict(manager.project.metadata), settings)


def import_package(package: Any, target: Any, repo: Any, login: str,
                   cancelled: Callable[[], bool] = never) -> Imported:
    """Unpack ``package`` into the new empty folder ``target`` and create the member's project there.

    Refused, with nothing written: a bad entry name, too many or too large entries, another format, a game plugin
    this Picoripi lacks, a package whose ``source_fingerprint`` differs from ``repo``'s ``collab.json`` (stale), a
    ``target`` that is not empty. An error or a cancel after the first file removes everything the import wrote.
    """
    target = Path(target)
    try:
        archive = zipfile.ZipFile(package)
    except (OSError, zipfile.BadZipFile):
        raise RepoError(tr("The package cannot be opened.")) from None
    with archive:
        _check_archive(archive.infolist())
        manifest = _manifest(archive)
        _member_json(archive, "base.json")
        if manifest["source_fingerprint"] != store.read_collab(repo)["source_fingerprint"]:
            raise RepoError(tr("This package is out of date: the shared project has a different game text. "
                               "Ask the owner for a new access package."))
        existed = target.exists()
        if existed and (not target.is_dir() or any(target.iterdir())):
            raise RepoError(tr("The folder '{folder}' is not empty. Choose a new folder.").format(folder=target))
        target.mkdir(parents=True, exist_ok=True)
        try:
            _unpack(archive, target, cancelled)
            return _create_project(archive, manifest, target, repo, login)
        except BaseException:
            _clear(target, existed)
            raise
