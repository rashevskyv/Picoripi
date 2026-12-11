"""Get Changes and Send My Changes: the member's two operations on the repo folder.

Both flush the editor, copy the rows on the GUI thread and do every file read and write in a worker. Get changes
the project only through ``DataStateProcessor``, saves the project with the app's own save, and writes ``base.json``
only after that save succeeded: if the base moved first, or the texts were lost with a closed unsaved project, the
taken texts would look like the member's own edits at the next Send.
"""
from __future__ import annotations

import dataclasses
import time
from typing import Any, Callable, List, Tuple

from PyQt6.QtWidgets import QDialog, QStatusBar

from components.collab_repo import session
from components.companion.strings_sync import StringConflictDialog, apply_phone_edits
from core.collab.repo import merge, store
from core.collab.repo.rows import BlockNames, build_index, take_snapshot
from core.i18n import tr
from utils.logging_utils import log_error

SHARED_GET = "SHARED_TRANSLATION"       # the action type of a text taken from the repo folder (undoable)
Row = Tuple[int, int, str, str]         # (block, string, new text, the text the row must still have)
LISTED = 20                             # rejected rows named in the Get message


def apply_rows(mw: Any, rows: List[Row]) -> List[Row]:
    """Write texts into the project through ``DataStateProcessor``; returns the rows left alone.

    A row whose current text is no longer the expected one (typed meanwhile, accepted by another proposal) is
    skipped, never overwritten."""
    processor = mw.data_processor
    applied, skipped, taken = [], [], set()
    for row in rows:
        # A second text for a row already taken in this batch is left alone, like a row that changed.
        fresh = (row[0], row[1]) not in taken and processor.get_current_string_text(row[0], row[1])[0] == row[3]
        (applied if fresh else skipped).append(row)
        taken.add((row[0], row[1]))
    apply_phone_edits(mw, [(b, s, text) for b, s, text, _old in applied], action_type=SHARED_GET)
    return skipped


def skipped_message(count: int) -> str:
    return tr("{count} rows changed meanwhile and were left alone; reload the list.").format(count=count)


def flush_editor(mw: Any) -> None:
    flush = getattr(getattr(mw, "editor_operation_handler", None), "stop_and_flush_editor_changes", None)
    if callable(flush):
        flush()                                   # text still being typed counts as the member's text


def get_skipped_message(count: int) -> str:
    return tr("{count} rows were changed in your project while Get ran and were left alone. "
              "The next Get offers them again.").format(count=count)


def applied_result(plan: merge.GetPlan, result: merge.GetResult, skipped: List[Row]) -> merge.GetResult:
    """The Get result with ``taken`` and ``replaced`` counting only rows that were written, so the message adds up."""
    left = {(b, s) for b, s, _t, _o in skipped}
    first = len(plan.take) + len(plan.edited_rows)
    return dataclasses.replace(
        result, taken=sum(1 for b, s, _t in plan.take if (b, s) not in left),
        edited=sum(1 for b, s, _t in plan.edited_rows if (b, s) not in left),
        replaced=sum(1 for b, s, _t in result.apply[first:] if (b, s) not in left))


def say(mw: Any, text: str, quiet: bool, detail: str = "", warning: bool = False) -> None:
    """A message box, or only the status bar when the operation ran by itself (``quiet``)."""
    if quiet:
        tell_failure(mw, text)
    else:
        session.notify(mw, text, warning, detail)


def tell_failure(mw: Any, text: str) -> None:
    """A failed save already showed its own error box; the status bar says what was not written."""
    bar = getattr(mw, "statusBar", None)          # the main window replaces QMainWindow.statusBar() with the bar itself
    bar = bar() if callable(bar) and not isinstance(bar, QStatusBar) else bar
    bar = bar if isinstance(bar, QStatusBar) else None
    if bar is not None:
        bar.showMessage(text, 15000)
    else:
        session.notify(mw, text, True)


def save_then(mw: Any, then: Callable[[], None], not_written: str = "") -> None:
    """Flush the editor and save the project with the app's own save; run ``then()`` only if the save succeeded.

    The files on disk are what a package zips and what the next start reads; the repo folder must never get ahead
    of them. ``not_written`` names what the failure left undone. The save holds the busy flag until it ends."""
    if session.refuse_if_busy(mw):
        return
    flush_editor(mw)
    done: List[bool] = []
    session.set_busy(mw, True)

    def finished(success: bool = False, *_details: Any) -> None:
        if done:
            return
        done.append(True)
        session.set_busy(mw, False)
        if success:
            then()
        else:
            tell_failure(mw, not_written or tr("The project could not be saved, so nothing was written to the "
                                               "repo folder."))

    handler = getattr(mw, "app_action_handler", None)
    if handler is None or not handler.save_data_action(ask_confirmation=False, on_finished_callback=finished):
        finished(False)


def _open(mw: Any):
    found = session.open_project(mw)
    if found is None:
        session.notify(mw, tr("Open a project first."))
    return found


# ------------------------------------------------------------------ Get

def get_changes(mw: Any) -> None:
    found = _open(mw)
    if found is None or session.refuse_if_busy(mw):
        return
    project_dir = found[1]
    flush_editor(mw)
    snapshot, names = take_snapshot(mw)
    mw.shared_get_attention = False                  # the user is looking at it now

    session.run_repo_call(mw, lambda cancelled: plan_work(project_dir, snapshot, names, cancelled),
                          lambda planned: _decide(mw, snapshot, names, *planned),
                          tr("Reading the shared translation…"))


def plan_work(project_dir: Any, snapshot: Any, names: BlockNames, cancelled: Callable[[], bool]):
    """Worker: the Get plan of the member. Returns ``(context, plan, base read for the plan)``."""
    ctx = session.load_context(project_dir)
    index = build_index(names, snapshot.data, cancelled)
    base = store.read_base(project_dir)                      # read once: the plan and the write use the same one
    plan = merge.plan_get(snapshot, index, store.read_collab(ctx.repo), store.read_main(ctx.repo, cancelled),
                          base, store.reviews_for(store.read_reviews(ctx.repo), ctx.login), cancelled)
    return ctx, plan, base


def _decide(mw: Any, snapshot: Any, names: BlockNames, ctx: session.Context, plan: merge.GetPlan,
            old_base: store.Base, quiet: bool = False) -> None:
    """Apply the plan. ``quiet``: no dialog and no box (the caller has already left out any plan with conflicts)."""
    chosen = set()
    if plan.conflicts:
        dialog = StringConflictDialog(
            plan.conflicts, mw, title=tr("Shared Translation Conflicts"),
            intro=tr("These rows changed in the shared translation and in this project. Choose the text to keep for "
                     "each row. Cancel changes nothing."),
            keep_label=tr("Keep my text:"), take_label=tr("Take the shared text:"),
            row_labels={c.key: f"{names.labels[c.block]} · {c.string + 1}" for c in plan.conflicts})
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return                                # nothing taken, base.json untouched
        chosen = dialog.phone_keys()
    result = merge.finish_get(plan, chosen)
    rows = [(b, s, text, snapshot.current(b, s) or "") for b, s, text in result.apply]
    try:
        skipped = apply_rows(mw, rows)
    except Exception as exc:                      # the base stays where it was: the next Get tries again
        log_error(f"Shared translation: applying the shared texts failed: {exc}", exc_info=True)
        say(mw, tr("The shared texts could not be applied: {error}").format(error=exc), quiet, warning=True)
        return
    base = merge.base_after_get(result, old_base, [(names[b][0], names[b][1], s) for b, s, _t, _o in skipped])
    save_then(mw, lambda: _write_base(mw, ctx, plan, applied_result(plan, result, skipped), base, len(skipped), names,
                                      quiet),
              tr("The project could not be saved, so the new base (base.json) was not written. "
                 "Get Changes offers the same texts again."))


def _write_base(mw: Any, ctx: session.Context, plan: merge.GetPlan, result: merge.GetResult, base: store.Base,
                skipped: int, names: BlockNames, quiet: bool = False) -> None:
    guard = session.WriteGuard()

    def work(cancelled):
        guard.begin_write(cancelled)
        store.write_base(ctx.project_dir, base)

    def done(_value: Any) -> None:
        text = merge.get_message(plan, result) + (" " + get_skipped_message(skipped) if skipped else "")
        mw.shared_last_get = (plan.base.revision, time.time())
        say(mw, text, quiet, rejected_details(plan, names))
        session.changed(mw)

    session.run_repo_call(mw, work, done, tr("Saving the new base…"), guard)


def rejected_details(plan: merge.GetPlan, names: BlockNames) -> str:
    """One line per row the owner rejected: block name · row number — reason (at most ``LISTED``)."""
    lines = [f"{names.label(r.key[0], r.key[1])} · {r.key[2] + 1} — {r.reason or tr('no reason given')}"
             for r in plan.rejected[:LISTED]]
    if len(plan.rejected) > LISTED:
        lines.append(tr("and {count} more").format(count=len(plan.rejected) - LISTED))
    return "\n".join(lines)


# ------------------------------------------------------------------ Send

def send_changes(mw: Any) -> None:
    """Save the project first: the inbox is built from the texts, and a crash must not lose what was sent."""
    found = _open(mw)
    if found is None:
        return
    save_then(mw, lambda: _send(mw, found[1]), tr("The project could not be saved, so nothing was sent."))


def _send(mw: Any, project_dir: Any) -> None:
    flush_editor(mw)
    snapshot, names = take_snapshot(mw)
    guard = session.WriteGuard()

    def work(cancelled):
        ctx = session.load_context(project_dir)
        role = session.file_role(store.read_members(ctx.repo), ctx.login)
        index = build_index(names, snapshot.data, cancelled)
        inbox = merge.build_inbox(snapshot, index, store.read_base(project_dir), role, ctx.login,
                                  store.reviews_for(store.read_reviews(ctx.repo), ctx.login),
                                  store.read_decisions(project_dir).approvals, cancelled)
        guard.begin_write(cancelled)
        store.write_inbox(ctx.repo, ctx.login, inbox)
        return len(inbox["changes"])

    def done(count: int) -> None:
        mw.shared_last_send = time.time()
        session.notify(mw, (tr("Sent {count} changes. They wait for the owner's decision.").format(count=count)
                            if count else tr("You have no changes to send.")))
        session.changed(mw)

    session.run_repo_call(mw, work, done, tr("Sending your changes…"), guard)
