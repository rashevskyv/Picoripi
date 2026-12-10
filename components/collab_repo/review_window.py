"""To Review…: the owner (or a moderator) goes through the members' proposed changes, then publishes.

One non-modal window per main window; it closes with the project. Files are read and written in a worker
(``session.run_in_background``); the text checks of a proposal (tags, width) run in short slices for the rows the
table shows, never in one loop. Accept, Edit and Publish are the owner's; a moderator only approves. Decisions
(rejections, approvals) are kept in ``collab/decisions.json`` until Publish.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from PyQt6 import sip
from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QCheckBox, QHBoxLayout, QInputDialog, QLabel, QListWidget, QPlainTextEdit, QPushButton, QSplitter,
    QHeaderView, QTableView, QTabWidget, QVBoxLayout, QWidget,
)

from components.collab_repo import session, sync
from components.collab_repo.share_dialog import MembersTable
from core.collab.repo import merge, store
from core.collab.repo.rows import build_index, take_snapshot
from core.collab.roles import HOST, allowed
from core.i18n import tr
from core.translation.layout_contract import place_fit_problems, text_fits_place
from plugins.common.tag_logic import TAG_STATUS_OK, compare_tags
from utils.thread_utils import safe_shutdown_thread, single_shot

SLICE = 12                     # proposals checked per timer tick
PROBLEMS = 6                   # the column of the lazily checked problems
CONFLICT_TINT = QBrush(QColor(201, 161, 59, 70))        # translucent: fits a light and a dark theme
WRAP_ROWS = 400                # up to this many rows the table grows each row to its whole text
ItemKey = Tuple[str, Tuple[str, str, int], str]


def HEADERS() -> List[str]:
    return [tr("Row"), tr("Member"), tr("Status"), tr("Was"), tr("Yours now"), tr("Proposal"), tr("Problems")]


def item_key(item: merge.ReviewItem) -> ItemKey:
    return item.login, item.key, item.text_hash


def problems_for(mw: Any, item: merge.ReviewItem) -> str:
    """The plugin's checks of the proposed text (GUI thread: they read the main window's rules)."""
    try:
        original = str(mw.data_store.data[item.block][item.string] or "")
    except (IndexError, TypeError):
        return tr("the row is no longer in the project")
    found = []
    scan = getattr(mw, "issue_scan_handler", None)
    rules = getattr(mw, "current_game_rules", None)
    if scan is not None and rules is not None:       # the same checks the editor's issue scan runs; changes nothing
        names = rules.get_problem_definitions() or {}
        ids = sorted({p for per_line in scan.analyze_text(item.block, item.string, item.proposal, original)
                      for p in per_line})
        found.extend(tr(str((names.get(p) or {}).get("name") or p)) for p in ids)       # as the editor tooltips do
    elif compare_tags(item.proposal, original)[0] != TAG_STATUS_OK:
        found.append(tr("the tags differ from the original"))
    if not text_fits_place(mw, original, item.proposal, item.block, item.string):
        found.append(tr("too long for the window"))
    elif "UNVERIFIED_LAYOUT" in place_fit_problems(getattr(mw, "current_game_rules", None), item.block, item.string,
                                                   item.proposal):
        found.append(tr("the window layout is not verified"))
    return "; ".join(found)


def navigate(mw: Any, block: int, string: int) -> None:
    """Jump the main editor to a row (the helper the search results use)."""
    handler = getattr(mw, "list_selection_handler", None)
    if handler is not None:
        handler.navigate_to_physical_string(block, string)


class ReviewModel(QAbstractTableModel):
    """The proposals as a table. The Problems column is filled lazily: only rows the view asks for are checked."""

    def __init__(self, compute: Callable[[merge.ReviewItem], str], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._compute = compute
        self._all: List[merge.ReviewItem] = []
        self._shown: List[merge.ReviewItem] = []
        self._conflicts_only = False
        self._row_of: Dict[ItemKey, int] = {}
        self._problems: Dict[ItemKey, str] = {}
        self._queue: List[merge.ReviewItem] = []
        self._queued: Set[ItemKey] = set()
        self._ticking = False

    # -- items
    def set_items(self, items: List[merge.ReviewItem]) -> None:
        self._all = list(items)
        self._problems.clear()
        self._queue.clear()
        self._queued.clear()
        self._refilter()

    def set_conflicts_only(self, on: bool) -> None:
        self._conflicts_only = on
        self._refilter()

    def _refilter(self) -> None:
        self.beginResetModel()
        self._shown = [i for i in self._all if i.status == "conflict" or not self._conflicts_only]
        self._row_of = {item_key(i): row for row, i in enumerate(self._shown)}
        self.endResetModel()

    def shown_count(self) -> int:
        return len(self._shown)

    def remove(self, items: List[merge.ReviewItem]) -> None:
        gone = {item_key(i) for i in items}
        self._all = [i for i in self._all if item_key(i) not in gone]
        self._refilter()

    def item_at(self, row: int) -> Optional[merge.ReviewItem]:
        return self._shown[row] if 0 <= row < len(self._shown) else None

    def shown(self) -> List[merge.ReviewItem]:
        return list(self._shown)

    def mark_approved(self, item: merge.ReviewItem, login: str) -> None:
        if login not in item.approved_by:
            item.approved_by.append(login)
        row = self._row_of.get(item_key(item), -1)
        if row >= 0:
            self.dataChanged.emit(self.index(row, 1), self.index(row, 1))

    # -- problems
    def problems_of(self, item: merge.ReviewItem) -> str:
        key = item_key(item)
        if key not in self._problems:
            self._problems[key] = self._compute(item)
        return self._problems[key]

    def _tick(self) -> None:
        self._ticking = False
        for item in self._queue[:SLICE]:
            self.problems_of(item)
            self._queued.discard(item_key(item))
            row = self._row_of.get(item_key(item), -1)
            if row >= 0:
                self.dataChanged.emit(self.index(row, PROBLEMS), self.index(row, PROBLEMS))
        del self._queue[:SLICE]
        self._schedule()

    def _schedule(self) -> None:
        if self._queue and not self._ticking:
            self._ticking = True
            single_shot(0, self, self._tick)

    # -- Qt model
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._shown)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(HEADERS())

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return HEADERS()[section]
        return None

    def _text(self, item: merge.ReviewItem, column: int) -> str:
        if column == 0:
            return f"{item.label or item.key[1]} · {item.key[2] + 1}"
        if column == 1:
            return item.login + (" · " + tr("approved by {names}").format(names=", ".join(item.approved_by))
                                 if item.approved_by else "")
        if column == 2:
            return tr("conflict") if item.status == "conflict" else ""
        if column == PROBLEMS:
            key = item_key(item)
            if key not in self._problems and key not in self._queued:
                self._queued.add(key)
                self._queue.append(item)
                self._schedule()
            return self._problems.get(key, "")
        return (item.base, item.mine, item.proposal)[column - 3]

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        item = self.item_at(index.row())
        if item is None:
            return None
        if role == Qt.ItemDataRole.BackgroundRole:
            return CONFLICT_TINT if item.status == "conflict" else None
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        return self._text(item, index.column())


@dataclass
class Loaded:
    ctx: session.Context
    members: List[store.Member]
    role: str                                   # the user's role as members.json spells it
    review: merge.ReviewList
    decisions: store.Decisions


def load_review(project_dir: Any, snapshot: Any, names: Any, cancelled: Callable[[], bool]) -> Loaded:
    """Worker: the inbox files, classified against the owner's current texts."""
    ctx = session.load_context(project_dir)
    index = build_index(names, snapshot.data, cancelled)
    members = store.read_members(ctx.repo)
    role = session.file_role(members, ctx.login)
    inboxes = store.read_inboxes(ctx.repo, members, index, cancelled)
    decisions = store.read_decisions(project_dir)
    rejected = merge.rejected_set(store.read_reviews(ctx.repo), decisions)
    return Loaded(ctx, members, role, merge.classify_inbox(snapshot, index, inboxes, rejected, cancelled), decisions)


class ReviewWindow(QWidget):
    def __init__(self, mw: Any):
        super().__init__(mw, Qt.WindowType.Window)
        self.mw = mw
        self._loaded: Optional[Loaded] = None
        self._decisions = store.Decisions()
        self._workers: List[Any] = []
        self._busy = False
        self._reload_wanted = False
        self.setWindowTitle(tr("To Review"))
        self.resize(1100, 700)
        self._build()

    # ------------------------------------------------------------ layout
    def _build(self) -> None:
        layout = QVBoxLayout(self)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.tabs = QTabWidget(self)
        layout.addWidget(self.tabs, 1)

        changes = QWidget(self)
        box = QVBoxLayout(changes)
        self.conflicts_only = QCheckBox(tr("Conflicts only"), changes)
        self.conflicts_only.toggled.connect(lambda on: self.model.set_conflicts_only(on))
        box.addWidget(self.conflicts_only)
        split = QSplitter(Qt.Orientation.Vertical, changes)
        self.model = ReviewModel(lambda item: problems_for(self.mw, item), self)
        self.table = QTableView(split)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        self.table.setWordWrap(True)
        self.table.setTextElideMode(Qt.TextElideMode.ElideNone)
        header = self.table.horizontalHeader()
        for column in range(self.model.columnCount()):       # the three texts and the problems share the width
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents if column < 3
                                        else QHeaderView.ResizeMode.Stretch)
        self.model.modelReset.connect(self._fit_rows)
        self.table.doubleClicked.connect(self._open_row)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._show_detail())
        split.addWidget(self.table)
        detail = QWidget(split)
        columns = QHBoxLayout(detail)
        self.detail: Dict[str, QPlainTextEdit] = {}
        for name, label in (("base", tr("Was")), ("mine", tr("Yours now")), ("proposal", tr("Proposal"))):
            column = QVBoxLayout()
            column.addWidget(QLabel(label, detail))
            edit = QPlainTextEdit(detail)
            edit.setReadOnly(True)
            self.detail[name] = edit
            column.addWidget(edit)
            columns.addLayout(column)
        self.problems = QLabel("", detail)
        self.problems.setWordWrap(True)
        split.addWidget(detail)
        split.setSizes([420, 200])
        box.addWidget(split, 1)
        box.addWidget(self.problems)
        buttons = QHBoxLayout()
        self.accept_button = QPushButton(tr("Accept"), changes)
        self.reject_button = QPushButton(tr("Reject…"), changes)
        self.edit_button = QPushButton(tr("Edit…"), changes)
        self.approve_button = QPushButton(tr("Approve"), changes)
        self.publish_button = QPushButton(tr("Publish"), changes)
        self.accept_button.clicked.connect(self.accept_selected)
        self.reject_button.clicked.connect(self.reject_selected)
        self.edit_button.clicked.connect(self.edit_selected)
        self.approve_button.clicked.connect(self.approve_selected)
        self.publish_button.clicked.connect(self.publish)
        for button in (self.accept_button, self.reject_button, self.edit_button, self.approve_button):
            buttons.addWidget(button)
        buttons.addStretch()
        self.publish_note = QLabel(tr("Nothing is published until you press this button."), changes)
        buttons.addWidget(self.publish_note)
        buttons.addWidget(self.publish_button)
        box.addLayout(buttons)
        self.tabs.addTab(changes, tr("Changes"))

        members = QWidget(self)
        members_box = QVBoxLayout(members)
        self.members = MembersTable(members)
        members_box.addWidget(self.members, 1)
        row = QHBoxLayout()
        add, remove = QPushButton(tr("Add member"), members), QPushButton(tr("Remove member"), members)
        add.clicked.connect(lambda: self.members.add_row())
        remove.clicked.connect(self.members.remove_selected)
        row.addWidget(add)
        row.addWidget(remove)
        row.addWidget(QLabel(tr("The member list is saved when you press Publish."), members))
        row.addStretch()
        members_box.addLayout(row)
        self.tabs.addTab(members, tr("Members"))

        self.skipped = QListWidget(self)
        self.tabs.addTab(self.skipped, tr("Skipped"))
        self._set_busy(False)

    def _fit_rows(self) -> None:
        """Rows grow to their whole text; a very long list keeps the default height (the pane shows the text)."""
        mode = (QHeaderView.ResizeMode.ResizeToContents if self.model.shown_count() <= WRAP_ROWS
                else QHeaderView.ResizeMode.Fixed)
        self.table.verticalHeader().setSectionResizeMode(mode)

    # ------------------------------------------------------------ state
    def _is_owner(self) -> bool:
        return self._loaded is not None and store.room_role(self._loaded.role) == HOST

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        owner, ready = self._is_owner(), self._loaded is not None and not busy and not session.busy(self.mw)
        for button in (self.accept_button, self.reject_button, self.edit_button, self.publish_button):
            button.setVisible(owner)
            button.setEnabled(ready)
        self.publish_note.setVisible(owner)
        self.approve_button.setVisible(self._loaded is not None and not owner)
        self.approve_button.setEnabled(ready)
        self.tabs.setTabVisible(1, owner)

    def _say(self, text: str) -> None:
        self.status.setText(text)

    def _start(self, work: Callable, on_ok: Callable[[Any], None], text: str) -> None:
        """Run ``work`` in the background with the buttons off; ``on_ok(value)`` on success, the message otherwise."""
        if session.refuse_if_busy(self.mw):
            return
        self._say(text)
        self._set_busy(True)

        def finished(ok: bool, value: Any) -> None:
            self._workers = [w for w in self._workers if not sip.isdeleted(w) and w.isRunning()]
            self._set_busy(False)
            if ok:
                on_ok(value)
            else:
                self._say(str(value))
                session.notify(self, str(value), True)
            if self._reload_wanted and not self._busy:
                self.reload()

        worker = session.run_in_background(self, work, finished, self.mw)
        if worker is not None:
            self._workers.append(worker)

    # ------------------------------------------------------------ loading
    def reload(self) -> None:
        """Read the inbox files again. A busy window keeps what it is doing: a late decision must not be lost."""
        if self._busy:
            self._reload_wanted = True            # runs when the current operation ends
            return
        self._reload_wanted = False
        found = session.open_project(self.mw)
        if found is None:
            self.close()
            return
        sync.flush_editor(self.mw)
        snapshot, names = take_snapshot(self.mw)
        self._start(lambda cancelled: load_review(found[1], snapshot, names, cancelled), self._on_loaded,
                    tr("Reading the inbox files…"))

    def _on_loaded(self, loaded: Loaded) -> None:
        if not allowed(store.room_role(loaded.role), "approve"):
            session.notify(self, tr("Only the owner and the moderators review changes."))
            self.close()
            return
        self._loaded, self._decisions = loaded, loaded.decisions
        self._set_busy(False)
        review = loaded.review
        self.model.set_items(review.items)
        self.members.set_members(loaded.members)
        self.skipped.clear()
        for skip in review.skipped:
            self.skipped.addItem(f"{skip.login}: {skip.reason}" + (f" ({skip.what})" if skip.what else ""))
        self.tabs.setTabText(2, tr("Skipped ({count})").format(count=len(review.skipped)))
        self._say(tr("{count} proposals to review. Already in your project: {done}. Already rejected: {rejected}.")
                  .format(count=len(review.items), done=review.already_in, rejected=review.already_rejected))
        self._show_detail()

    # ------------------------------------------------------------ the table
    def _selected(self) -> List[merge.ReviewItem]:
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        return [item for item in (self.model.item_at(r) for r in rows) if item is not None]

    def _show_detail(self) -> None:
        items = self._selected()
        item = items[0] if items else None
        for name, edit in self.detail.items():
            edit.setPlainText(getattr(item, name) if item else "")
        self.problems.setText((tr("Problems: {text}").format(text=self.model.problems_of(item)) if
                               item and self.model.problems_of(item) else ""))

    def _open_row(self, index: QModelIndex) -> None:
        item = self.model.item_at(index.row())
        if item is not None:
            navigate(self.mw, item.block, item.string)

    # ------------------------------------------------------------ decisions
    def _save_decisions(self) -> None:
        if self._loaded is None:
            return
        snapshot, folder = copy.deepcopy(self._decisions), self._loaded.ctx.project_dir
        self._start(lambda _cancelled: store.write_decisions(folder, snapshot),
                    lambda _v: self._say(tr("Decision saved.")), tr("Saving the decision…"))

    def _apply_items(self, rows: List[Tuple[merge.ReviewItem, str]],
                     then: Callable[[List[Tuple[merge.ReviewItem, str]]], None]) -> None:
        """Write proposals into the project, drop the applied ones from the list, save the project, then ``then``.

        A row that is no longer as the list showed it is left alone and the window reloads after the save."""
        if session.refuse_if_busy(self.mw):
            return
        skipped = sync.apply_rows(self.mw, [(i.block, i.string, text, i.mine) for i, text in rows])
        left = {(b, s) for b, s, _t, _o in skipped}
        applied = [(i, t) for i, t in rows if (i.block, i.string) not in left]
        self.model.remove([i for i, _t in applied])

        def saved() -> None:
            then(applied)
            if skipped:
                session.notify(self, sync.skipped_message(len(skipped)))
                self.reload()

        sync.save_then(self.mw, saved, tr("The project could not be saved, so nothing was written to the repo folder."))

    def accept_selected(self) -> None:
        items = self._selected()
        if items and self._is_owner() and not self._busy:
            self._apply_items([(i, i.proposal) for i in items], lambda applied: self._say(
                tr("Accepted {count}. They are in your project; Publish writes them to the repo folder.")
                .format(count=len(applied))) if applied else None)

    def reject_selected(self) -> None:
        items = self._selected()
        if not items or not self._is_owner() or self._busy:
            return
        reason, ok = QInputDialog.getText(self, tr("Reject"), tr("The reason the member will see:"))
        if not ok:
            return
        for item in items:
            store.add_rejections(self._decisions.rejected, item.login,
                                 [store.Rejection(item.key, item.text_hash, reason.strip())])
        self.model.remove(items)
        self._save_decisions()

    def edit_selected(self) -> None:
        items = self._selected()
        if len(items) != 1 or not self._is_owner() or self._busy:
            return
        item = items[0]
        edited, ok = QInputDialog.getMultiLineText(self, tr("Edit"), tr("The text to accept:"), item.proposal)
        if not ok:
            return
        def decided(applied: List[Tuple[merge.ReviewItem, str]]) -> None:
            if not applied:                       # the row changed meanwhile: nothing was accepted, nothing is recorded
                return
            if edited != item.proposal:
                merge.accepted_with_edit(self._decisions, item)
            self._save_decisions()

        self._apply_items([(item, edited)], decided)

    def approve_selected(self) -> None:
        items = self._selected()
        if not items or self._loaded is None or self._busy:
            return
        me = self._loaded.ctx.login
        for item in items:
            approval = store.Approval(item.login, item.key, item.text_hash)
            if not any((a.author, a.key, a.text_hash) == (approval.author, approval.key, approval.text_hash)
                       for a in self._decisions.approvals):
                self._decisions.approvals.append(approval)
            self.model.mark_approved(item, me)
        self._save_decisions()

    # ------------------------------------------------------------ publish
    def publish(self) -> None:
        if self._loaded is None or not self._is_owner() or self._busy:
            return
        members = self.members.members()
        if not session.confirm(self, tr("Write the current project texts, the member list and your decisions to the "
                                        "repo folder? Nothing is published until you press this button.")):
            return
        sync.save_then(self.mw, lambda: self._publish(members))        # main comes from the saved project

    def _publish(self, members: List[store.Member]) -> None:
        if self._loaded is None or self._busy:
            return
        snapshot, names = take_snapshot(self.mw)
        ctx, decisions, guard = self._loaded.ctx, copy.deepcopy(self._decisions), session.WriteGuard()

        def work(cancelled):
            index = build_index(names, snapshot.data, cancelled)
            old = store.read_collab(ctx.repo)
            role = session.file_role(store.read_members(ctx.repo), ctx.login)      # the core refuses a non-owner
            plan = merge.plan_publish(snapshot, index, role, members, old["project"], old,
                                      store.read_reviews(ctx.repo), decisions, cancelled)
            if merge.nothing_to_publish(plan, ctx.repo, ctx.project_dir, decisions, cancelled):
                return None                              # the repo folder stays as it is: no new revision
            guard.begin_write(cancelled)
            merge.write_publish(ctx.repo, ctx.project_dir, plan)
            return plan.collab["revision"]

        self._start(work, self._published, tr("Publishing…"))

    def _published(self, revision: Optional[int]) -> None:
        if revision is None:
            session.notify(self, tr("Nothing new to publish."))
            return
        session.notify(self, tr("Published revision {revision}.").format(revision=revision))
        self.reload()

    # ------------------------------------------------------------ closing
    def closeEvent(self, event) -> None:
        for worker in self._workers:
            if not sip.isdeleted(worker):
                if worker.isRunning():
                    session.set_busy(self.mw, False)            # its result will not come
                safe_shutdown_thread(worker, worker, timeout_ms=1000)
        self._workers = []
        if getattr(self.mw, "shared_review_window", None) is self:
            self.mw.shared_review_window = None
        super().closeEvent(event)


def open_review(mw: Any) -> None:
    """To Review…: one window per main window."""
    if session.open_project(mw) is None:
        session.notify(mw, tr("Open a project first."))
        return
    window = getattr(mw, "shared_review_window", None)
    if not isinstance(window, ReviewWindow) or sip.isdeleted(window):
        window = ReviewWindow(mw)
        mw.shared_review_window = window
    window.show()
    window.raise_()
    window.activateWindow()
    window.reload()


def close_for(mw: Any) -> None:
    """The project changed or closed: its review window shows the old project."""
    window = getattr(mw, "shared_review_window", None)
    if isinstance(window, ReviewWindow) and not sip.isdeleted(window):
        window.close()
    mw.shared_review_window = None
