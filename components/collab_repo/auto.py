"""Shared Translation by itself: Send after a save, Get every five minutes, and the toolbar of a shared project.

One ``AutoSync`` per main window (``mw.shared_auto``). It never opens a dialog: a result goes to the status bar and
to the toolbar label, and a Get with conflicts only marks the Get button, because the choices belong to the user.

Order matters: Get saves the project and only then writes ``base.json``. A Send computed between those two steps
would send the texts just taken as the member's own. So every start is checked on the GUI thread against the busy
flag of the main window (Get holds it from the first step to the base write), against a running save and against an
open modal dialog; a blocked start tries again later.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional, Tuple

from PyQt6 import sip
from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QApplication, QLabel, QToolBar

from components.collab_repo import session, sync
from components.collab_repo.review_window import load_review
from core.collab.repo import merge, store
from core.collab.repo.rows import build_index, take_snapshot
from core.i18n import tr
from utils.thread_utils import safe_shutdown_thread

SEND_DELAY_MS = 3000                      # after a save; a new save moves it
GET_EVERY_MS = 5 * 60 * 1000
OPEN_CHECK_MS = 5000                      # one check after a shared project opened
SEND_ROLES = ("translator", "moderator")
REVIEW_ROLES = ("owner", "moderator")
SETTING_SEND, SETTING_GET = "shared_auto_send", "shared_auto_get"


def send_work(project_dir: Any, snapshot: Any, names: Any, guard: session.WriteGuard,
              cancelled: Callable[[], bool]) -> Tuple[str, int, bool]:
    """Worker: the member's inbox. Returns ``(role, change count, written)``; an owner or observer sends nothing."""
    ctx = session.load_context(project_dir)
    role = session.file_role(store.read_members(ctx.repo), ctx.login)
    if role not in SEND_ROLES:
        return role, 0, False
    index = build_index(names, snapshot.data, cancelled)
    inbox = merge.build_inbox(snapshot, index, store.read_base(project_dir), role, ctx.login,
                              store.reviews_for(store.read_reviews(ctx.repo), ctx.login),
                              store.read_decisions(project_dir).approvals, cancelled)
    if store.inbox_is_current(ctx.repo, ctx.login, inbox):
        return role, len(inbox["changes"]), False
    guard.begin_write(cancelled)
    store.write_inbox(ctx.repo, ctx.login, inbox)
    return role, len(inbox["changes"]), True


def poll_work(project_dir: Any, snapshot: Any, names: Any, unsaved: bool, may_get: bool,
              cancelled: Callable[[], bool]) -> Tuple[str, Optional[int], Any]:
    """Worker: the role, the number of proposals to review (owner, moderator) and the Get plan (members).

    No plan while the project has unsaved changes: the plan would be made against texts that are not saved."""
    ctx = session.load_context(project_dir)
    role = session.file_role(store.read_members(ctx.repo), ctx.login)
    pending = len(load_review(project_dir, snapshot, names, cancelled).review.items) if role in REVIEW_ROLES else None
    planned = sync.plan_work(project_dir, snapshot, names, cancelled) if may_get and not unsaved and role != "owner" else None
    return role, pending, planned


class AutoSync(QObject):
    def __init__(self, mw: Any):
        super().__init__(mw)
        self.mw = mw
        self.send_on, self.get_on = self._stored(SETTING_SEND), self._stored(SETTING_GET)
        self.role: Optional[str] = None
        self.pending: Optional[int] = None
        self._dir: Any = None
        self._worker: Any = None
        self._send_timer = self._timer(True, self._send_due)
        self._open_timer = self._timer(True, self._poll)
        self._get_timer = self._timer(False, self._poll)
        self._get_timer.setInterval(GET_EVERY_MS)
        self.toolbar = QToolBar(tr("Shared Translation"), mw)
        self.toolbar.setObjectName("shared_translation_toolbar")
        self.buttons: Dict[str, Any] = {}
        for name, text in (("send", tr("Send")), ("get", tr("Get")), ("review", tr("To Review"))):
            action = self.toolbar.addAction(text)
            action.triggered.connect(lambda _c=False, n=name: self._press(n))
            self.buttons[name] = action
        self.label = QLabel("", self.toolbar)
        self.toolbar.addWidget(self.label)
        if hasattr(mw, "addToolBar"):
            mw.addToolBar(self.toolbar)
        self.toolbar.hide()
        saved = getattr(mw, "project_saved", None)
        if saved is not None:
            saved.connect(self.note_saved)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    # ------------------------------------------------------------ settings and state
    @staticmethod
    def _stored(name: str) -> bool:
        from handlers.collab_handler import load_settings
        return bool(load_settings().get(name, True))

    def set_option(self, name: str, on: bool) -> None:
        from handlers.collab_handler import save_settings
        if name == SETTING_SEND:
            self.send_on = on
        else:
            self.get_on = on
        save_settings(**{name: on})                      # the file follows from a worker

    def _timer(self, single: bool, slot: Callable[[], None]) -> QTimer:
        timer = QTimer(self)
        timer.setSingleShot(single)
        timer.timeout.connect(slot)
        return timer

    def _shared_dir(self) -> Any:
        found = session.open_project(self.mw)
        return found[1] if found is not None and session.is_shared(found[1]) else None

    def blocked(self) -> bool:
        """Something runs that a quiet operation must not meet: another operation, a save, a load, a dialog."""
        mw = self.mw
        return bool(session.busy(mw) or getattr(mw, "is_saving_data", False) or getattr(mw, "is_loading_data", False)
                    or QApplication.activeModalWidget() is not None)

    def refresh(self) -> None:
        from components.collab_repo import menu
        menu.refresh(self.mw)

    def update(self) -> None:
        """The toolbar and the timers follow the open project (called by ``menu.refresh``)."""
        folder = self._shared_dir()
        if folder != self._dir:                          # another project: what was learned about the old one is void
            self._dir, self.role, self.pending = folder, None, None
            self.mw.shared_get_attention = False
            self._send_timer.stop()
            self._open_timer.stop()
        if folder is not None and not self._get_timer.isActive():
            self._get_timer.start()
        elif folder is None and self._get_timer.isActive():
            self._get_timer.stop()
        self.toolbar.setVisible(folder is not None)
        if folder is None:
            return
        menu_actions = self.mw.shared_actions
        for name, action in self.buttons.items():
            action.setEnabled(menu_actions[name].isEnabled())
        self.buttons["review"].setVisible(self.role in REVIEW_ROLES)
        self.buttons["send"].setVisible(self.role not in ("owner", "observer"))     # they have nothing to send
        self.buttons["review"].setText(tr("To Review ({count})").format(count=self.pending or 0)
                                       if self.pending else tr("To Review"))
        self.buttons["get"].setText(tr("Get (conflicts)") if getattr(self.mw, "shared_get_attention", False)
                                    else tr("Get"))
        self.label.setText(self._label_text())

    def _label_text(self) -> str:
        parts = []
        sent = getattr(self.mw, "shared_last_send", None)
        got = getattr(self.mw, "shared_last_get", None)
        if sent:
            parts.append(tr("Sent {time}").format(time=time.strftime("%H:%M", time.localtime(sent))))
        if got:
            parts.append(tr("Got revision {revision} at {time}").format(
                revision=got[0], time=time.strftime("%H:%M", time.localtime(got[1]))))
        return " · ".join(parts)

    def _press(self, name: str) -> None:
        self.mw.shared_actions[name].trigger()

    def project_opened(self) -> None:
        """A project finished loading: show the toolbar and look once at the repo folder soon."""
        self.refresh()
        if self._shared_dir() is not None:
            self._open_timer.start(OPEN_CHECK_MS)

    def status(self, text: str) -> None:
        sync.tell_failure(self.mw, text)
        self.update()

    # ------------------------------------------------------------ Send on save
    def note_saved(self) -> None:
        """The project was saved (GUI thread): send what the member changed, a moment later."""
        if self.send_on and self.role not in ("owner", "observer") and self._shared_dir() is not None:
            self._send_timer.start(SEND_DELAY_MS)

    def _send_due(self) -> None:
        folder = self._shared_dir()
        if not self.send_on or folder is None:
            return
        if self.blocked():
            self._send_timer.start(SEND_DELAY_MS)         # a Get may be between its save and its base
            return
        snapshot, names = take_snapshot(self.mw)
        guard = session.WriteGuard()
        self._worker = session.run_in_background(
            self, lambda cancelled: send_work(folder, snapshot, names, guard, cancelled),
            lambda ok, value: self._sent(folder, ok, value), self.mw)

    def _sent(self, folder: Any, ok: bool, value: Any) -> None:
        if folder != self._dir:
            return
        if not ok:
            self.status(tr("Send failed: {error}").format(error=value))
            return
        role, count, written = value
        self.role = role
        if written:
            self.mw.shared_last_send = time.time()
            if count:
                self.status(tr("Sent {count} changes.").format(count=count))
                return
        self.update()

    # ------------------------------------------------------------ Get and the review count on a timer
    def _poll(self) -> None:
        folder = self._shared_dir()
        if folder is None:
            return
        if self.blocked() or (self._worker is not None and not sip.isdeleted(self._worker)
                              and self._worker.isRunning()):
            self._open_timer.start(OPEN_CHECK_MS)         # busy now (a project still loading): try again soon
            return
        unsaved = bool(getattr(getattr(self.mw, "data_store", None), "unsaved_changes", False))
        snapshot, names = take_snapshot(self.mw)
        may_get = self.get_on
        self._worker = session.run_in_background(
            self, lambda cancelled: poll_work(folder, snapshot, names, unsaved, may_get, cancelled),
            lambda ok, value: self._polled(folder, snapshot, names, ok, value), self.mw)

    def _polled(self, folder: Any, snapshot: Any, names: Any, ok: bool, value: Any) -> None:
        if folder != self._dir:
            return
        if not ok:
            self.status(tr("The shared translation could not be read: {error}").format(error=value))
            return
        self.role, self.pending, planned = value
        self.update()
        if planned is None or self.blocked() or getattr(self.mw.data_store, "unsaved_changes", False):
            return                                        # typed or opened something meanwhile: the next tick
        ctx, plan, base = planned
        self.mw.shared_get_attention = bool(plan.conflicts)
        if plan.conflicts:                                # only the user decides a conflict
            self.status(tr("The shared translation has conflicts with your texts. Press Get to decide."))
            return
        self.update()
        if not plan.take and not plan.edited_rows and plan.base.revision == base.revision:
            return                                        # nothing new
        sync._decide(self.mw, snapshot, names, ctx, plan, base, quiet=True)

    def shutdown(self) -> None:
        for timer in (self._send_timer, self._open_timer, self._get_timer):
            timer.stop()
        if self._worker is not None and not sip.isdeleted(self._worker):
            safe_shutdown_thread(self._worker, self._worker, timeout_ms=1000)
        self._worker = None
