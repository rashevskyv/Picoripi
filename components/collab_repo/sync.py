"""Get Changes and Send My Changes: the member's two operations on the repo folder.

Both flush the editor, copy the rows on the GUI thread and do every file read and write in a worker. Get changes
the project only through ``DataStateProcessor`` and writes ``base.json`` only after that succeeded: if the base moved
first, taken texts would look like the member's own edits at the next Send.
"""
from __future__ import annotations

from typing import Any, List

from PyQt6.QtWidgets import QDialog

from components.collab_repo import session
from components.companion.strings_sync import StringConflictDialog, apply_phone_edits
from core.collab.repo import merge, store
from core.collab.repo.rows import build_index, take_snapshot
from core.i18n import tr
from utils.logging_utils import log_error

SHARED_GET = "SHARED_TRANSLATION"       # the action type of a text taken from the repo folder (undoable)


def apply_rows(mw: Any, rows: List[tuple]) -> None:
    """Write texts into the project through ``DataStateProcessor`` and refresh the touched blocks."""
    apply_phone_edits(mw, rows, action_type=SHARED_GET)


def flush_editor(mw: Any) -> None:
    flush = getattr(getattr(mw, "editor_operation_handler", None), "stop_and_flush_editor_changes", None)
    if callable(flush):
        flush()                                   # text still being typed counts as the member's text


def _open(mw: Any):
    found = session.open_project(mw)
    if found is None:
        session.notify(mw, tr("Open a project first."))
    return found


# ------------------------------------------------------------------ Get

def get_changes(mw: Any) -> None:
    found = _open(mw)
    if found is None:
        return
    project_dir = found[1]
    flush_editor(mw)
    snapshot, names = take_snapshot(mw)

    def work(cancelled):
        ctx = session.load_context(project_dir)
        index = build_index(names, snapshot.data, cancelled)
        plan = merge.plan_get(snapshot, index, store.read_collab(ctx.repo), store.read_main(ctx.repo, cancelled),
                              store.read_base(project_dir),
                              store.reviews_for(store.read_reviews(ctx.repo), ctx.login), cancelled)
        return ctx, plan

    session.run_repo_call(mw, work, lambda planned: _decide(mw, *planned), tr("Reading the shared translation…"))


def _decide(mw: Any, ctx: session.Context, plan: merge.GetPlan) -> None:
    chosen = set()
    if plan.conflicts:
        dialog = StringConflictDialog(
            plan.conflicts, mw, title=tr("Shared Translation Conflicts"),
            intro=tr("These rows changed in the shared translation and in this project. Choose the text to keep for "
                     "each row. Cancel changes nothing."),
            keep_label=tr("Keep my text:"), take_label=tr("Take the shared text:"))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return                                # nothing taken, base.json untouched
        chosen = dialog.phone_keys()
    result = merge.finish_get(plan, chosen)
    try:
        apply_rows(mw, result.apply)
    except Exception as exc:                      # the base stays where it was: the next Get tries again
        log_error(f"Shared translation: applying the shared texts failed: {exc}", exc_info=True)
        session.notify(mw, tr("The shared texts could not be applied: {error}").format(error=exc), True)
        return
    session.run_repo_call(mw, lambda _cancelled: store.write_base(ctx.project_dir, result.base),
                          lambda _done: session.notify(mw, merge.get_message(plan, result)),
                          tr("Saving the new base…"))


# ------------------------------------------------------------------ Send

def send_changes(mw: Any) -> None:
    found = _open(mw)
    if found is None:
        return
    project_dir = found[1]
    flush_editor(mw)
    snapshot, names = take_snapshot(mw)

    def work(cancelled):
        ctx = session.load_context(project_dir)
        role = session.file_role(store.read_members(ctx.repo), ctx.login)
        index = build_index(names, snapshot.data, cancelled)
        inbox = merge.build_inbox(snapshot, index, store.read_base(project_dir), role, ctx.login,
                                  store.reviews_for(store.read_reviews(ctx.repo), ctx.login),
                                  store.read_decisions(project_dir).approvals, cancelled)
        store.write_inbox(ctx.repo, ctx.login, inbox)
        return len(inbox["changes"])

    session.run_repo_call(
        mw, work,
        lambda count: session.notify(mw, tr("Sent {count} changes. They wait for the owner's decision.")
                                     .format(count=count)),
        tr("Sending your changes…"))
