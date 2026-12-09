"""Rows of a shared project: row keys, hashes, text values, the source fingerprint, logins and the key index.

A row is named ``(source file, block key, row number)`` -- never by the saved-translation prefix, which
repeats for the parts of one source file. The block key is the ordinal of the block among the blocks of its
source file in load order, so every part of a multi-part file (an N64 ROM, a container) has its own and a
rename of a block changes no key. The name the user sees is a separate label. In a file-mode project the file
part is fixed: the user's file name never enters a key. No Qt here; the one adapter that reads the main window
(``take_snapshot``) only copies lists, so it is safe on the GUI thread.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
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
    labels: Optional[BlockNames] = None

    def label(self, file: str, block: str) -> str:
        """The block name the user sees, for messages (a key holds the ordinal, not the name)."""
        return self.labels.label(file, block) if self.labels is not None else block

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
    index = RowIndex(list(names), {}, {}, names if isinstance(names, BlockNames) else None)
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
    labels = getattr(names, "labels", None) or [n for _f, n in names]
    return RowsSnapshot(data, edited_file, edited, prefixes(names), {str(i): n for i, n in enumerate(labels)})


def original_at(snapshot: RowsSnapshot, block: int, string: int) -> str:
    value = snapshot.data[block][string]
    return "" if value is None else str(value)


def value_at(snapshot: RowsSnapshot, block: int, string: int) -> Optional[str]:
    """The row's current text value (``None`` = untranslated)."""
    return text_value(snapshot.current(block, string) or "", original_at(snapshot, block, string))


FILE_MODE_FILE = "single_file"   # file part of every key of a file-mode project: the user's file name is private


class BlockNames(List[BlockName]):
    """The ``(file, block key)`` of every data-store block, plus ``labels``: the name the user sees for each block.

    A label is for words on the screen only. It never enters a key, so a rename changes no key."""

    labels: List[str]

    def __init__(self, keys: Sequence[BlockName] = (), labels: Sequence[str] = ()):
        super().__init__(keys)
        self.labels = list(labels)
        self._where: Dict[BlockName, int] = {}
        for position, key in enumerate(self):
            self._where.setdefault(key, position)       # the first block with a key, like ``list.index``

    def label(self, file: str, block: str) -> str:
        position = self._where.get((file, block))
        return self.labels[position] if position is not None and position < len(self.labels) else block


def _file_part(block: Any, file_mode: bool) -> str:
    """The file part of a block's key. Directory mode: its source path. File mode: the user's file name must not
    enter a key, so a block that is a member of the container file gets its inner path (``a/b.bmg``), and any
    other block ``single_file``. The ordinal then counts inside one inner file, not across the whole project."""
    if block is None:
        return FILE_MODE_FILE
    if not file_mode:
        return str(block.source_file).replace("\\", "/")
    meta = getattr(block, "metadata", None) or {}
    container = str(meta.get("archive_rel_path") or "").replace("\\", "/").strip("/")
    inner = str(meta.get("archive_file_name") or "").replace("\\", "/").strip("/")
    if not container or not inner:
        return FILE_MODE_FILE
    name = container.split("/")[-1]
    return "/".join(p for p in inner.split("/") if p and p != name) or FILE_MODE_FILE


def block_names_of(mw: Any) -> BlockNames:
    """``(file part, block key)`` of every data-store block, with the display labels. GUI thread: one pass.

    The block key is the ordinal (``0000``, ``0001``...) of the block among the data-store blocks of the same
    source file. The data store holds the blocks in the order the load worker emitted them: project blocks in
    the order the project sync appended them (the parse order of the file), the parts of one parsed file in
    their parse order. A rename changes ``Block.name`` and ``block_names`` only, so it moves no ordinal. The
    source fingerprint covers every key and original text, so two projects that differ in that order are refused.

    A directory-mode project names a row by its source path. A file-mode project (one ROM or file) must not:
    the file is named by the user, so its file part is fixed and every member gets the same keys."""
    store = mw.data_store
    project = mw.project_manager.project if mw.project_manager and mw.project_manager.project else None
    blocks = project.blocks if project else []
    file_mode = bool(project) and not project.metadata.get("is_directory_mode", True)
    mapping = getattr(mw, "block_to_project_file_map", None) or {}
    counts: Dict[str, int] = {}
    keys, labels = [], []
    for i in range(len(store.data or [])):
        p = mapping.get(i)
        project_block = blocks[p] if p is not None and p < len(blocks) else None
        file = _file_part(project_block, file_mode)
        fallback = project_block.name if project_block else f"block_{i}"
        labels.append(str((store.block_names or {}).get(str(i)) or fallback))
        ordinal = counts.get(file, 0)
        counts[file] = ordinal + 1
        keys.append((file, f"{ordinal:04d}"))
    return BlockNames(keys, labels)


def take_snapshot(mw: Any) -> Tuple[RowsSnapshot, BlockNames]:
    """Copy what a shared-translation operation needs (GUI thread; list copies only)."""
    store = mw.data_store
    data = [list(b) if isinstance(b, list) else [] for b in (store.data or [])]
    edited_file = [list(b) if isinstance(b, list) else [] for b in (store.edited_file_data or [])]
    names = block_names_of(mw)
    return make_snapshot(names, data, edited_file, dict(store.edited_data)), names
