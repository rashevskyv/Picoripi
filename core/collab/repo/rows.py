"""Rows of a shared project: row keys, hashes, text values, the source fingerprint, logins and the key index.

A row is named ``(source file, block name, row number)`` -- never by the saved-translation prefix, which
repeats for the parts of one source file. Block names are the names the data store shows, so every part of a
multi-part file (an N64 ROM, a container) has its own. In a file-mode project the file part is fixed and the
file stem is dropped from the block part: the user's file name never enters a key. No Qt here; the one adapter that reads the main window
(``take_snapshot``) only copies lists, so it is safe on the GUI thread.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from core.companion_strings import RowsSnapshot
from core.companion_sync import _never as never      # the "not cancelled" default; re-exported for the package
from core.i18n import tr

Key = Tuple[str, str, int]          # (source file, block name, row)
BlockName = Tuple[str, str]         # (source file, block name) of one data-store block

_LOGIN = re.compile(r"[A-Za-z0-9_-]{1,39}")
# A login becomes a file name; Windows cannot create these.
_DEVICE_NAMES = {"CON", "PRN", "AUX", "NUL"} | {f"{d}{n}" for d in ("COM", "LPT") for n in range(1, 10)}


class RepoError(Exception):
    """A refusal; the message is meant for the user."""


class Cancelled(RepoError):
    """The worker was asked to stop."""


def src_hash(text: str) -> str:
    """The first 16 hex characters of the sha256 of the exact text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def effective(value: Optional[str], original: str) -> str:
    """A text value as a string: ``None`` means the original text."""
    return original if value is None else value


def text_value(current: str, original: str) -> Optional[str]:
    """``None`` when the row is untranslated: the original text must never be published as a translation."""
    return None if current == original else current


def text_hash(value: Optional[str], original: str) -> str:
    return src_hash(effective(value, original))


def key_string(file: str, block: str, row: int) -> str:
    return f"{file}::{block}::{row}"


def sanitize_login(raw: Any) -> str:
    """The login, or ``RepoError``: ASCII letters, digits, ``-`` and ``_``, 1 to 39 characters, no Windows device name."""
    login = str(raw or "").strip()
    if not _LOGIN.fullmatch(login) or login.upper() in _DEVICE_NAMES:
        raise RepoError(tr("A login may use only the letters A-Z, digits, '-' and '_', 1 to 39 characters."))
    return login


def same_login(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def duplicate_blocks(names: Sequence[BlockName]) -> List[BlockName]:
    """The ``(file, block name)`` pairs that more than one block has; such a project cannot be shared."""
    seen, dups = set(), []
    for name in names:
        if name in seen and name not in dups:
            dups.append(name)
        seen.add(name)
    return dups


@dataclass
class RowIndex:
    """Where every shared row sits in this project, and the hash of its original text."""

    names: List[BlockName]
    keys: Dict[Key, Tuple[int, int]]
    src: Dict[Key, str]

    def fingerprint(self) -> str:
        """The sha256 of the sorted lines ``file TAB block TAB row TAB src``."""
        lines = sorted(f"{f}\t{b}\t{r}\t{h}" for (f, b, r), h in self.src.items())
        return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def build_index(names: Sequence[BlockName], data: Sequence[Sequence[Any]],
                cancelled: Callable[[], bool] = never) -> RowIndex:
    """Index the originals. A project whose ``(file, block name)`` is not unique is refused."""
    dups = duplicate_blocks(names)
    if dups:
        shown = ", ".join(f"{file} / {name}" for file, name in dups[:5])
        raise RepoError(tr("This project cannot be shared: these blocks have the same file and name: {blocks}. "
                           "Rename one of each pair.").format(blocks=shown))
    index = RowIndex(list(names), {}, {})
    for b, (file, name) in enumerate(names):
        if cancelled():
            raise Cancelled(tr("Synchronization cancelled."))
        for s, original in enumerate(data[b] if b < len(data) else []):
            key = (file, name, s)
            index.keys[key] = (b, s)
            index.src[key] = src_hash("" if original is None else str(original))
    return index


def prefixes(names: Sequence[BlockName]) -> List[str]:
    return [f"{file}::{name}::" for file, name in names]


def make_snapshot(names: Sequence[BlockName], data: List[List[Any]], edited_file: List[List[Any]],
                  edited: Dict[Tuple[int, int], str]) -> RowsSnapshot:
    """A ``RowsSnapshot`` whose keys are ours (``file::block::row``)."""
    return RowsSnapshot(data, edited_file, edited, prefixes(names), {str(i): n for i, (_f, n) in enumerate(names)})


def original_at(snapshot: RowsSnapshot, block: int, string: int) -> str:
    value = snapshot.data[block][string]
    return "" if value is None else str(value)


def value_at(snapshot: RowsSnapshot, block: int, string: int) -> Optional[str]:
    """The row's current text value (``None`` = untranslated)."""
    return text_value(snapshot.current(block, string) or "", original_at(snapshot, block, string))


FILE_MODE_FILE = "single_file"   # file part of every key of a file-mode project: the user's file name is private
FILE_MODE_BLOCK = "block"        # block part that replaces the file stem in such a project


def _without_stem(name: str, stems: Sequence[str]) -> str:
    """A file-mode block name with the user's file stem replaced: ``Zelda`` -> ``block``, ``Zelda (Part 2)`` ->
    ``block (Part 2)``. Names a plugin gives to the parts of a file (``Code``, ``Scene 3``) stay."""
    for stem in stems:
        if stem and name == stem:
            return FILE_MODE_BLOCK
        if stem and name.startswith(stem + " ("):
            return FILE_MODE_BLOCK + name[len(stem):]
    return name


def block_names_of(mw: Any) -> List[BlockName]:
    """``(file part, block part)`` of every data-store block. GUI thread: one pass over the blocks.

    A directory-mode project names a row by its source path and block name. A file-mode project (one ROM or
    file) must not: the file is named by the user, so its key uses fixed parts and every member gets the same."""
    store = mw.data_store
    project = mw.project_manager.project if mw.project_manager and mw.project_manager.project else None
    blocks = project.blocks if project else []
    file_mode = bool(project) and not project.metadata.get("is_directory_mode", True)
    mapping = getattr(mw, "block_to_project_file_map", None) or {}
    out = []
    for i in range(len(store.data or [])):
        p = mapping.get(i)
        project_block = blocks[p] if p is not None and p < len(blocks) else None
        file = project_block.source_file if project_block else FILE_MODE_FILE
        fallback = project_block.name if project_block else f"block_{i}"
        name = str((store.block_names or {}).get(str(i)) or fallback)
        if file_mode and project_block:
            stems = (PurePosixPath(str(file).replace("\\", "/")).stem, project_block.name)
            file, name = FILE_MODE_FILE, _without_stem(name, stems)
        out.append((str(file).replace("\\", "/"), name))
    return out


def take_snapshot(mw: Any) -> Tuple[RowsSnapshot, List[BlockName]]:
    """Copy what a shared-translation operation needs (GUI thread; list copies only)."""
    store = mw.data_store
    data = [list(b) if isinstance(b, list) else [] for b in (store.data or [])]
    edited_file = [list(b) if isinstance(b, list) else [] for b in (store.edited_file_data or [])]
    names = block_names_of(mw)
    return make_snapshot(names, data, edited_file, dict(store.edited_data)), names
