"""The operations of shared translation, as pure functions over a snapshot and the loaded files.

Get: ``plan_get`` sorts the shared texts against this project (take / conflict / already in / unknown) and
changes nothing; ``finish_get`` turns the user's conflict choices into the texts to apply and the new base.
Send: ``build_inbox``. To review (owner): ``classify_inbox``. Publish (owner): ``plan_publish`` and
``write_publish``. A text value is a string, or ``None`` for "the original text" (never publish an
untranslated row's original). Functions that read a lot take ``cancelled`` and raise ``Cancelled``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from core.collab.repo import store
from core.collab.repo.rows import (Cancelled, Key, RepoError, RowIndex, effective, key_string, never, original_at,
                                   sanitize_login, text_hash, value_at)
from core.collab.repo.store import (Approval, Base, Decisions, Inboxes, Member, Rejection, Rows, Skipped)
from core.collab.roles import HOST, allowed
from core.companion_strings import RowsSnapshot, StringConflict, sort_phone_edits
from core.i18n import tr


def _check(cancelled: Callable[[], bool]) -> None:
    if cancelled():
        raise Cancelled(tr("Synchronization cancelled."))


# ------------------------------------------------------------------ Get

@dataclass
class GetPlan:
    take: List[Tuple[int, int, str]]                 # (block, string, text) to apply without asking
    conflicts: List[StringConflict]                  # key is ``key_string``; ``phone`` is the shared text
    accepted: int                                    # own changes the owner took over as they are
    rejected: List[Rejection]                        # own changes the owner rejected (still in the project)
    unknown: int                                     # shared rows this project does not have
    base: Base                                       # base.json after the Get
    edited_rows: List[Tuple[int, int, str]] = field(default_factory=list)   # owner's edit of own change: taken, no conflict

    @property
    def edited(self) -> int:
        return len(self.edited_rows)


@dataclass
class GetResult:
    apply: List[Tuple[int, int, str]]                # take, then edited rows, then the replaced conflicts
    base: Base
    taken: int
    kept: int                                        # conflicts decided "keep mine"
    replaced: int                                    # conflicts decided "take the shared text"
    edited: int = 0                                  # accepted with an edit


def plan_get(snapshot: RowsSnapshot, index: RowIndex, collab: Dict[str, Any], main: Rows, base: Base,
             rejections: List[Rejection], cancelled: Callable[[], bool] = never) -> GetPlan:
    """Sort the shared rows that changed since ``base`` against this project. Writes nothing."""
    if collab["source_fingerprint"] != index.fingerprint():
        raise RepoError(tr("The game text of this project differs from the shared one. "
                           "Ask the owner for a new access package."))
    pending, unknown = [], 0
    for file, blocks in main.items():
        for name, rows in blocks.items():
            _check(cancelled)
            for row, (src, theirs) in enumerate(rows):
                key = (file, name, row)
                pos = index.keys.get(key)
                if pos is None or index.src[key] != src:
                    unknown += 1
                    continue
                old = base.value(key)
                if theirs == old:
                    continue
                original = original_at(snapshot, *pos)
                pending.append({"key": key_string(*key), "block": pos[0], "string": pos[1], "original": original,
                                "translation": effective(theirs, original), "base": effective(old, original)})
    sorted_ = sort_phone_edits(pending, snapshot)
    taken = {(b, s) for b, s, _t in sorted_.take}
    accepted = sum(1 for p in pending if p["key"] in sorted_.resolved and (p["block"], p["string"]) not in taken)
    rejected, edited_keys = [], set()
    for r in rejections:
        pos = index.keys.get(r.key)
        if pos and text_hash(value_at(snapshot, *pos), original_at(snapshot, *pos)) == r.text_hash:
            if r.edited:
                edited_keys.add(key_string(*r.key))
            else:
                rejected.append(r)
    conflicts, edited_rows = [], []
    for c in sorted_.conflicts:                      # the owner's edit of the member's own text is not a conflict
        if c.key in edited_keys:
            edited_rows.append((c.block, c.string, c.phone))
        else:
            conflicts.append(c)
    return GetPlan(sorted_.take, conflicts, accepted, rejected, unknown + sorted_.unknown,
                   Base(collab["revision"], store.main_values(main)), edited_rows)


def finish_get(plan: GetPlan, take_theirs: Iterable[str]) -> GetResult:
    """``take_theirs``: keys (``StringConflict.key``) the user decided to replace. Others keep the user's text."""
    chosen = set(take_theirs)
    replaced = [(c.block, c.string, c.phone) for c in plan.conflicts if c.key in chosen]
    return GetResult(plan.take + plan.edited_rows + replaced, plan.base, len(plan.take),   # taken: rows not changed
                     len(plan.conflicts) - len(replaced), len(replaced), plan.edited)


def base_after_get(result: GetResult, old: Base, skipped: Iterable[Key]) -> Base:
    """The base to write after a Get. A row whose text could not be applied (it changed meanwhile) keeps its old
    base value, so the next Get sees the shared text as new and the row is not taken as the member's own change."""
    files = {f: {b: list(rows) for b, rows in blocks.items()} for f, blocks in result.base.files.items()}
    for file, block, row in skipped:
        rows = files.get(file, {}).get(block)
        if rows is not None and row < len(rows):
            rows[row] = old.value((file, block, row))
    return Base(result.base.revision, files)


def get_message(plan: GetPlan, result: GetResult) -> str:
    return tr("Got revision {revision}: {taken} texts taken, {kept} conflicts kept as yours, "
              "{replaced} replaced by the shared text, {accepted} of your changes accepted, "
              "{edited} accepted with an edit, "
              "{rejected} rejected, {unknown} rows skipped (not in this project).").format(
        revision=plan.base.revision, taken=result.taken, kept=result.kept, replaced=result.replaced,
        accepted=plan.accepted, edited=result.edited, rejected=len(plan.rejected), unknown=plan.unknown)


# ------------------------------------------------------------------ Send

def build_inbox(snapshot: RowsSnapshot, index: RowIndex, base: Base, role: str, login: str,
                rejections: List[Rejection], approvals: List[Approval],
                cancelled: Callable[[], bool] = never) -> Dict[str, Any]:
    """The whole ``inbox/<login>.json``: every row whose text differs from ``base``, minus rejected texts."""
    room = store.room_role(role)
    login = sanitize_login(login)                    # the same string write_inbox names the file by
    if not allowed(room, "edit"):
        raise RepoError(tr("Your role may not send changes."))
    rejected = {(r.key, r.text_hash) for r in rejections}
    changes = []
    for b, (file, name) in enumerate(index.names):
        _check(cancelled)
        for s in range(len(snapshot.data[b])):
            key = (file, name, s)
            value, old = value_at(snapshot, b, s), base.value(key)
            if value == old or (key, text_hash(value, original_at(snapshot, b, s))) in rejected:
                continue
            changes.append({"file": file, "block": name, "row": s, "src": index.src[key], "base": old, "text": value})
    may_approve = allowed(room, "approve")
    return {"format": store.FORMAT, "login": login, "revision": base.revision, "changes": changes,
            "approvals": [{"login": a.author, "file": a.key[0], "block": a.key[1], "row": a.key[2],
                           "text_hash": a.text_hash} for a in approvals] if may_approve else [],
            "comments": [], "votes": [], "glossary": []}


# ------------------------------------------------------------------ To review

@dataclass
class ReviewItem:
    login: str
    key: Key
    block: int
    string: int
    src: str
    base: str                                        # texts as strings (original text for an untranslated row)
    mine: str
    proposal: str
    status: str                                      # "clean" or "conflict"
    approved_by: List[str]
    text_hash: str
    label: str = ""                                  # the block name the user sees (the key holds an ordinal)


@dataclass
class ReviewList:
    items: List[ReviewItem] = field(default_factory=list)
    already_in: int = 0
    already_rejected: int = 0
    skipped: List[Skipped] = field(default_factory=list)


def rejected_set(reviews: Dict[str, List[Rejection]], decisions: Decisions) -> Dict[str, Set[Tuple[Key, str]]]:
    """Per member login (lower case): the ``(key, text_hash)`` pairs already rejected, published or not."""
    out: Dict[str, Set[Tuple[Key, str]]] = {}
    for source in (reviews, decisions.rejected):
        for login, rows in source.items():
            out.setdefault(login.lower(), set()).update((r.key, r.text_hash) for r in rows)
    return out


def classify_inbox(snapshot: RowsSnapshot, index: RowIndex, inboxes: Inboxes,
                   rejected: Dict[str, Set[Tuple[Key, str]]], cancelled: Callable[[], bool] = never) -> ReviewList:
    out = ReviewList(skipped=list(inboxes.skipped))
    approved: Dict[Tuple[str, Key, str], List[str]] = {}
    for a in inboxes.approvals:
        approved.setdefault((a.author.lower(), a.key, a.text_hash), []).append(a.approver)
    for change in inboxes.changes:
        _check(cancelled)
        b, s = index.keys[change.key]
        original = original_at(snapshot, b, s)
        mine, proposal = value_at(snapshot, b, s), change.text
        digest = text_hash(proposal, original)
        if mine == proposal:
            out.already_in += 1
        elif (change.key, digest) in rejected.get(change.login.lower(), ()):
            out.already_rejected += 1
        else:
            out.items.append(ReviewItem(
                change.login, change.key, b, s, change.src, effective(change.base, original),
                effective(mine, original), effective(proposal, original),
                "clean" if mine == change.base else "conflict",
                approved.get((change.login.lower(), change.key, digest), []), digest,
                index.label(change.key[0], change.key[1])))
    return out


# ------------------------------------------------------------------ Publish

def accepted_with_edit(decisions: Decisions, item: ReviewItem) -> None:
    """The owner accepts proposal ``item`` as an edited text: the proposal itself is recorded as rejected, so the
    next review does not show it again and the member's Get reports why. Apply the edited text yourself."""
    store.add_rejections(decisions.rejected, item.login,
                         [Rejection(item.key, item.text_hash, tr("Accepted with an edit."), edited=True)])


@dataclass
class PublishPlan:
    collab: Dict[str, Any]
    members: List[Member]
    main: Rows
    reviews: Dict[str, List[Rejection]]
    base: Base


def plan_publish(snapshot: RowsSnapshot, index: RowIndex, role: str, members: List[Member], project: Dict[str, Any],
                 old_collab: Optional[Dict[str, Any]], old_reviews: Dict[str, List[Rejection]],
                 decisions: Decisions, cancelled: Callable[[], bool] = never) -> PublishPlan:
    """What Publish writes. ``old_collab`` is ``None`` for the first Publish (revision 1)."""
    if store.room_role(role) != HOST:
        raise RepoError(tr("Only the owner can publish."))
    store.check_members(members)
    main: Rows = {}
    for b, (file, name) in enumerate(index.names):
        _check(cancelled)
        main.setdefault(file, {})[name] = [(index.src[(file, name, s)], value_at(snapshot, b, s))
                                           for s in range(len(snapshot.data[b]))]
    store.check_main(main)                           # everything is checked here: write_publish only writes
    spellings = {m.login.lower(): m.login for m in members}
    reviews: Dict[str, List[Rejection]] = {}
    for source in (old_reviews, decisions.rejected):
        for login, rows in source.items():
            store.add_rejections(reviews, sanitize_login(login), rows, spellings)
    revision = (old_collab["revision"] if old_collab else 0) + 1
    collab = {"project": project, "source_fingerprint": index.fingerprint(), "revision": revision,
              "repos": (old_collab or {}).get("repos") or {"translation": "", "patch_gc": "", "patch_hd": ""}}
    return PublishPlan(collab, members, main, reviews, Base(revision, store.main_values(main)))


def _same_collab(plan: PublishPlan, stored: Dict[str, Any]) -> bool:
    """``collab.json`` as the plan would write it, without the revision (a Publish raises it), equals the stored one."""
    def shown(collab: Dict[str, Any]) -> Tuple[Any, ...]:
        return (tuple(collab["project"].get(k, "") for k in ("id", "name", "plugin")),
                collab["source_fingerprint"], collab["repos"])
    return shown(plan.collab) == shown(stored)


def nothing_to_publish(plan: PublishPlan, repo: Any, project_dir: Any, decisions: Decisions,
                       cancelled: Callable[[], bool] = never) -> bool:
    """Publishing ``plan`` would write nothing new: ``main/`` (texts and original-text hashes), ``collab.json``,
    the member list and the reviews equal the repo folder's, the owner's local base is the one Publish would
    write, and the owner made no decision since the last Publish. A repo file that cannot be read is something
    to publish: Publish rewrites it."""
    if decisions.approvals or any(decisions.rejected.values()):
        return False
    try:
        stored = store.read_collab(repo)
        base = store.read_base(project_dir)
        same_members = sorted((m.login.lower(), m.role) for m in plan.members) == sorted(
            (m.login.lower(), m.role) for m in store.read_members(repo))
        return (same_members and _same_collab(plan, stored) and plan.main == store.read_main(repo, cancelled)
                and plan.reviews == store.read_reviews(repo)
                and base.revision == stored["revision"] and base.files == plan.base.files)
    except Cancelled:
        raise
    except RepoError:
        return False


def write_publish(repo: Any, project_dir: Any, plan: PublishPlan) -> None:
    """Write the repo folder, then ``base.json``, then clear the local decisions that are now in ``reviews/``.

    ``plan_publish`` has checked every name, so this only does disk writes. The files are written one by one,
    ``collab.json`` last. After a crash in between, a reader can see ``main/`` newer than ``revision``. That is
    harmless: Get compares texts with its own base, not revisions. Publish again to finish."""
    store.write_main(repo, plan.main)
    store.write_members(repo, plan.members)
    store.write_reviews(repo, plan.reviews)
    store.write_collab(repo, plan.collab)
    store.write_base(project_dir, plan.base)
    store.write_decisions(project_dir, Decisions())
