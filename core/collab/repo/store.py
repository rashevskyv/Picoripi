"""Read, write and validate the files of a shared-translation repo folder and of the local state.

Repo folder: ``collab.json``, ``members.json``, ``main/<source file>.json``, ``inbox/<login>.json``,
``reviews/<login>.json``. Local state (project folder, never in the repo): ``collab/config.json``,
``collab/base.json``, ``collab/decisions.json``. Every file is UTF-8 JSON with a ``format`` number; another
number is refused, never half-read. ``read_inboxes`` is the trust boundary: an inbox file arrives from outside
and is accepted only row by row, and only what passes every check.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from core.collab.repo.rows import (Cancelled, Key, RepoError, RowIndex, never, same_login, sanitize_login)
from core.collab.roles import HOST, MODERATOR, OBSERVER, TRANSLATOR, allowed
from core.i18n import tr
from utils.atomic_io import atomic_write_json

FORMAT = 2      # 2: a file-mode project's keys no longer hold the user's file name; format 1 folders are refused
MAX_INBOX_BYTES = 20_000_000
MAX_TEXT = 100_000
FILE_ROLES = {"owner": HOST, "moderator": MODERATOR, "translator": TRANSLATOR, "observer": OBSERVER}

Rows = Dict[str, Dict[str, List[Tuple[str, Optional[str]]]]]    # file -> block -> [(src, text value)]
Values = Dict[str, Dict[str, List[Optional[str]]]]              # file -> block -> [text value]
_HASH = re.compile(r"[0-9a-f]{16}")


@dataclass
class Member:
    login: str
    role: str                       # a key of FILE_ROLES
    id: Any = None


@dataclass
class Rejection:
    key: Key
    text_hash: str
    reason: str = ""
    edited: bool = False            # the owner took the row with an edit: the member gets the shared text, no conflict


@dataclass
class Approval:
    author: str                     # the member whose change is approved
    key: Key
    text_hash: str
    approver: str = ""              # filled when read from an inbox


@dataclass
class Change:
    login: str
    key: Key
    src: str
    base: Optional[str]
    text: Optional[str]


@dataclass
class Skipped:
    login: str
    reason: str
    what: str = ""


@dataclass
class Inboxes:
    changes: List[Change] = field(default_factory=list)
    approvals: List[Approval] = field(default_factory=list)
    skipped: List[Skipped] = field(default_factory=list)


@dataclass
class Base:
    """The main texts as of the last Get."""
    revision: int = 0
    files: Values = field(default_factory=dict)

    def value(self, key: Key) -> Optional[str]:
        rows = self.files.get(key[0], {}).get(key[1], [])
        return rows[key[2]] if key[2] < len(rows) else None


@dataclass
class Decisions:
    """What the owner or a moderator decided here and has not published or sent yet."""
    rejected: Dict[str, List[Rejection]] = field(default_factory=dict)    # member login -> rejections
    approvals: List[Approval] = field(default_factory=list)


# ------------------------------------------------------------------ low level

def _write(path: Path, data: Dict[str, Any]) -> None:
    atomic_write_json(path, {"format": FORMAT, **data}, ensure_ascii=False, indent=1)


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RepoError(tr("{name} is missing.").format(name=path.name)) from None
    except (OSError, ValueError, RecursionError) as exc:      # RecursionError: JSON nested a hundred thousand deep
        raise RepoError(tr("{name} cannot be read: {error}").format(name=path.name, error=exc)) from None


def _load(path: Path) -> Dict[str, Any]:
    data = _json(path)
    if not isinstance(data, dict):
        raise RepoError(tr("{name} is not a shared-translation file.").format(name=path.name))
    found = data.get("format")
    if type(found) is not int or found != FORMAT:
        raise RepoError(tr("{name} has format {found}; this version of Picoripi reads format {expected}.")
                        .format(name=path.name, found=found, expected=FORMAT))
    return data


def _str(value: Any) -> bool:
    """A string that can be written as UTF-8 (JSON can carry a lone surrogate, a file cannot)."""
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _row(value: Any) -> bool:
    return type(value) is int and value >= 0


def _opt(value: Any) -> bool:
    return value is None or (_str(value) and len(value) <= MAX_TEXT)


def _hash(value: Any) -> bool:
    return isinstance(value, str) and _HASH.fullmatch(value) is not None


def room_role(role: Any) -> str:
    """The room role (``core.collab.roles``) of a file role; ``RepoError`` for any other string."""
    if role not in FILE_ROLES:
        raise RepoError(tr("Unknown role '{role}'.").format(role=role))
    return FILE_ROLES[role]


def reviews_for(reviews: Dict[str, List[Rejection]], login: str) -> List[Rejection]:
    """The rejections filed under ``login``, however its case is spelled."""
    return [r for name, rows in reviews.items() if name.lower() == login.lower() for r in rows]


def add_rejections(target: Dict[str, List[Rejection]], login: str, rows: List[Rejection],
                   spellings: Optional[Dict[str, str]] = None) -> None:
    """Add ``rows`` to ``target`` under one spelling of ``login`` (``spellings``: lower case -> as in members.json),
    without repeating a ``(key, text_hash)`` that is there."""
    spelled = (spellings or {}).get(login.lower())
    name = spelled or next((k for k in target if k.lower() == login.lower()), login)
    known = target.setdefault(name, [])
    have = {(r.key, r.text_hash) for r in known}
    for r in rows:
        if (r.key, r.text_hash) not in have:
            have.add((r.key, r.text_hash))
            known.append(r)


def _bad(path: Path, why: str = "") -> RepoError:
    return RepoError(tr("{name} is damaged: {why}").format(name=path.name, why=why or tr("unexpected content")))


def safe_path(root: Path, relative: str, suffix: str = ".json") -> Path:
    """``root/<relative><suffix>``; a name that could leave ``root`` is refused."""
    parts = relative.split("/")
    if not relative or "\\" in relative or ":" in relative or any(p in ("", ".", "..") for p in parts):
        raise RepoError(tr("The file name '{name}' is not allowed.").format(name=relative))
    path = root.joinpath(*parts[:-1], parts[-1] + suffix)
    if not path.resolve().is_relative_to(root.resolve()):
        raise RepoError(tr("The file name '{name}' is not allowed.").format(name=relative))
    return path


def main_path(repo: Any, file: str) -> Path:
    return safe_path(Path(repo) / "main", file)


# ------------------------------------------------------------------ repo files

def read_collab(repo: Any) -> Dict[str, Any]:
    path = Path(repo) / "collab.json"
    data = _load(path)
    project, repos = data.get("project"), data.get("repos") or {}
    if not (isinstance(project, dict) and _str(data.get("source_fingerprint")) and _row(data.get("revision"))
            and isinstance(repos, dict)):
        raise _bad(path)
    return {"project": project, "source_fingerprint": data["source_fingerprint"], "revision": data["revision"],
            "repos": {k: str(repos.get(k) or "") for k in ("translation", "patch_gc", "patch_hd")}}


def write_collab(repo: Any, collab: Dict[str, Any]) -> None:
    project = {k: collab["project"].get(k, "") for k in ("id", "name", "plugin")}      # an allow-list, nothing else leaks
    _write(Path(repo) / "collab.json", {"project": project, "source_fingerprint": collab["source_fingerprint"],
                                        "revision": collab["revision"], "repos": collab["repos"]})


def check_members(members: List[Member]) -> None:
    seen = set()
    for m in members:
        sanitize_login(m.login)
        room_role(m.role)
        if m.login.lower() in seen:
            raise RepoError(tr("The login '{login}' is listed twice.").format(login=m.login))
        seen.add(m.login.lower())
    if sum(m.role == "owner" for m in members) != 1:
        raise RepoError(tr("The member list must have exactly one owner."))


def read_members(repo: Any) -> List[Member]:
    path = Path(repo) / "members.json"
    raw = _load(path).get("members")
    if not isinstance(raw, list) or not all(isinstance(m, dict) for m in raw):
        raise _bad(path)
    if not all(_str(m.get("login")) and _str(m.get("role")) for m in raw):
        raise _bad(path, tr("a member without a login or a role"))
    members = [Member(m["login"], m["role"], m.get("id")) for m in raw]
    try:
        check_members(members)
    except RepoError as exc:
        raise _bad(path, str(exc)) from None
    return members


def write_members(repo: Any, members: List[Member]) -> None:
    check_members(members)
    _write(Path(repo) / "members.json",
           {"members": [{"login": m.login, "id": m.id, "role": m.role} for m in members]})


def read_main(repo: Any, cancelled: Callable[[], bool] = never) -> Rows:
    root = Path(repo) / "main"
    out: Rows = {}
    for path in sorted(root.rglob("*.json")) if root.is_dir() else []:
        if cancelled():
            raise Cancelled(tr("Synchronization cancelled."))
        data = _load(path)
        file = path.relative_to(root).as_posix()[:-len(".json")]
        blocks = data.get("blocks")
        if data.get("file") != file or not isinstance(blocks, dict):
            raise _bad(path)
        out[file] = {}
        for name, rows in blocks.items():
            if not isinstance(rows, list) or not all(
                    isinstance(r, dict) and _hash(r.get("src")) and _opt(r.get("text")) for r in rows):
                raise _bad(path)
            out[file][name] = [(r["src"], r["text"]) for r in rows]
    return out


def check_main(main: Rows) -> None:
    """Refuse a file name that cannot be a path under ``main/`` (call before the first write)."""
    for file in main:
        safe_path(Path("main"), file)


def write_main(repo: Any, main: Rows) -> None:
    check_main(main)
    for file, blocks in main.items():
        _write(main_path(repo, file), {"file": file, "blocks": {
            name: [{"src": src, "text": text} for src, text in rows] for name, rows in blocks.items()}})


def main_values(main: Rows) -> Values:
    return {f: {b: [text for _src, text in rows] for b, rows in blocks.items()} for f, blocks in main.items()}


def _rejection(item: Any) -> Optional[Rejection]:
    if not (isinstance(item, dict) and _str(item.get("file")) and _str(item.get("block")) and _row(item.get("row"))
            and _hash(item.get("text_hash"))):
        return None
    return Rejection((item["file"], item["block"], item["row"]), item["text_hash"], str(item.get("reason") or ""),
                     item.get("edited") is True)


def _rejection_json(r: Rejection) -> Dict[str, Any]:
    out = {"file": r.key[0], "block": r.key[1], "row": r.key[2], "text_hash": r.text_hash, "reason": r.reason}
    if r.edited:
        out["edited"] = True                         # written only when set: files without it stay as they were
    return out


def read_reviews(repo: Any) -> Dict[str, List[Rejection]]:
    """Every ``reviews/<login>.json``: the owner's rejections per member (the file stem is the login).

    A file whose stem is not a valid login is ignored: it cannot belong to a member, and a later Publish
    must not fail on it."""
    folder = Path(repo) / "reviews"
    out: Dict[str, List[Rejection]] = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            sanitize_login(path.stem)
        except RepoError:
            continue
        raw = _load(path).get("rejected")
        parsed = [_rejection(i) for i in raw] if isinstance(raw, list) else None
        if parsed is None or None in parsed:
            raise _bad(path)
        out[path.stem] = parsed
    return out


def write_reviews(repo: Any, reviews: Dict[str, List[Rejection]]) -> None:
    for login, rejected in reviews.items():
        _write(Path(repo) / "reviews" / f"{sanitize_login(login)}.json",
               {"rejected": [_rejection_json(r) for r in rejected]})


def inbox_is_current(repo: Any, login: str, inbox: Dict[str, Any]) -> bool:
    """``inbox/<login>.json`` already holds exactly ``inbox`` (a quiet Send then writes nothing)."""
    try:
        text = (Path(repo) / "inbox" / f"{sanitize_login(login)}.json").read_text(encoding="utf-8")
        return json.loads(text) == inbox
    except (OSError, ValueError):
        return False


def write_inbox(repo: Any, login: str, inbox: Dict[str, Any]) -> None:
    """Replace ``inbox/<login>.json``. ``login`` is written as ``members.json`` spells it."""
    _write(Path(repo) / "inbox" / f"{sanitize_login(login)}.json", inbox)


# ------------------------------------------------------------------ the trust boundary

def read_inboxes(repo: Any, members: List[Member], index: RowIndex,
                 cancelled: Callable[[], bool] = never) -> Inboxes:
    """The changes and approvals of every inbox file that passes the checks, and what was skipped and why."""
    out = Inboxes()
    by_login = {m.login.lower(): m for m in members}
    folder = Path(repo) / "inbox"
    done: Set[str] = set()                      # one file per member
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if cancelled():
            raise Cancelled(tr("Synchronization cancelled."))
        _read_inbox(path, by_login, index, out, done)
    return out


def _read_inbox(path: Path, by_login: Dict[str, Member], index: RowIndex, out: Inboxes, done: Set[str]) -> None:
    try:
        sanitize_login(path.stem)               # ASCII only: no look-alike letter can lower-case into a login
        member = by_login.get(path.stem.lower())
    except RepoError:
        member = None
    login = member.login if member else path.stem

    def skip(reason: str, what: str = "") -> None:
        out.skipped.append(Skipped(login, reason, what))

    if member is None:
        return skip(tr("not a member of this project"))
    if member.login.lower() in done:
        return skip(tr("the member has another inbox file"))
    done.add(member.login.lower())
    role = room_role(member.role)
    if not allowed(role, "edit"):
        return skip(tr("this role may not send changes"))
    try:
        if not path.is_file() or path.stat().st_size > MAX_INBOX_BYTES:
            return skip(tr("the file is too large"))
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return skip(tr("the file is not valid JSON"))
    if not isinstance(data, dict) or type(data.get("format")) is not int or data["format"] != FORMAT:
        return skip(tr("the file has an unsupported format"))
    if not _str(data.get("login")) or not same_login(data["login"], path.stem):
        return skip(tr("the login inside the file differs from the file name"))
    changes, approvals = data.get("changes"), data.get("approvals") or []
    if not isinstance(changes, list) or not isinstance(approvals, list):
        return skip(tr("the file has the wrong structure"))
    seen = set()
    for item in changes:
        change, why = _change(member, item, index)
        if change is None:
            skip(why, _what(item, index))
        elif change.key in seen:
            skip(tr("the row is listed twice"), _what(item, index))
        else:
            seen.add(change.key)
            out.changes.append(change)
    for item in approvals:
        approval, why = _approval(member, item, by_login, index, allowed(role, "approve"))
        if approval is None:
            skip(why, _what(item, index))
        else:
            out.approvals.append(approval)


def _what(item: Any, index: RowIndex) -> str:
    """The row an item names, for the Skipped list: file / block name / row (a key holds only the ordinal)."""
    if isinstance(item, dict):
        block = item.get("block")
        label = index.label(str(item.get("file")), block) if isinstance(block, str) else block
        return f"{item.get('file')} / {label} / {item.get('row')}"
    return ""


def _key_of(item: Dict[str, Any]) -> Optional[Key]:
    if _str(item.get("file")) and _str(item.get("block")) and _row(item.get("row")):
        return (item["file"], item["block"], item["row"])
    return None


def _change(member: Member, item: Any, index: RowIndex) -> Tuple[Optional[Change], str]:
    if not isinstance(item, dict) or _key_of(item) is None or not _hash(item.get("src")) \
            or not _opt(item.get("base")) or not _opt(item.get("text")) or "base" not in item or "text" not in item:
        return None, tr("the change has the wrong structure")
    key = _key_of(item)
    if key not in index.keys:
        return None, tr("the row is not in this project")
    if index.src[key] != item["src"]:
        return None, tr("the original text of the row differs")
    return Change(member.login, key, item["src"], item["base"], item["text"]), ""


def _approval(member: Member, item: Any, by_login: Dict[str, Member], index: RowIndex,
              may: bool) -> Tuple[Optional[Approval], str]:
    if not isinstance(item, dict) or _key_of(item) is None or not _str(item.get("login")) \
            or not _hash(item.get("text_hash")):
        return None, tr("the approval has the wrong structure")
    if not may:
        return None, tr("this role may not approve")
    author = by_login.get(item["login"].lower())
    if author is None or author.login == member.login:
        return None, tr("the approval names no other member")
    key = _key_of(item)
    if key not in index.keys:
        return None, tr("the row is not in this project")
    return Approval(author.login, key, item["text_hash"], member.login), ""


# ------------------------------------------------------------------ local state

def _state(project_dir: Any, name: str) -> Path:
    return Path(project_dir) / "collab" / name


def read_config(project_dir: Any) -> Optional[Dict[str, str]]:
    """``{"repo": path, "login": login}``, or ``None`` when the project is not shared."""
    path = _state(project_dir, "config.json")
    if not path.is_file():
        return None
    data = _load(path)
    return {"repo": str(data.get("repo") or ""), "login": str(data.get("login") or "")}


def write_config(project_dir: Any, repo: str, login: str) -> None:
    _write(_state(project_dir, "config.json"), {"repo": str(repo), "login": sanitize_login(login)})


def read_base(project_dir: Any) -> Base:
    path = _state(project_dir, "base.json")
    if not path.is_file():
        return Base()
    data = _load(path)
    files = data.get("files")
    if not _row(data.get("revision")) or not isinstance(files, dict) or not all(
            isinstance(blocks, dict) and all(isinstance(rows, list) and all(_opt(t) for t in rows)
                                             for rows in blocks.values()) for blocks in files.values()):
        raise _bad(path)
    return Base(data["revision"], files)


def write_base(project_dir: Any, base: Base) -> None:
    _write(_state(project_dir, "base.json"), {"revision": base.revision, "files": base.files})


def read_decisions(project_dir: Any) -> Decisions:
    path = _state(project_dir, "decisions.json")
    if not path.is_file():
        return Decisions()
    data = _load(path)
    rejected, approvals = data.get("rejected") or {}, data.get("approvals") or []
    if not isinstance(rejected, dict) or not isinstance(approvals, list):
        raise _bad(path)
    out = Decisions()
    for login, items in rejected.items():
        parsed = [_rejection(i) for i in items] if isinstance(items, list) else [None]
        if None in parsed:
            raise _bad(path)
        out.rejected[login] = parsed
    for item in approvals:
        key = _key_of(item) if isinstance(item, dict) else None
        if key is None or not _str(item.get("login")) or not _hash(item.get("text_hash")):
            raise _bad(path)
        out.approvals.append(Approval(item["login"], key, item["text_hash"]))
    return out


def write_decisions(project_dir: Any, decisions: Decisions) -> None:
    _write(_state(project_dir, "decisions.json"), {
        "rejected": {login: [_rejection_json(r) for r in rows] for login, rows in decisions.rejected.items()},
        "approvals": [{"login": a.author, "file": a.key[0], "block": a.key[1], "row": a.key[2],
                       "text_hash": a.text_hash} for a in decisions.approvals]})
