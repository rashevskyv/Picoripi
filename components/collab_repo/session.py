"""What every shared-translation window needs: the open project, its repo link, the profile login, the workers.

A repo operation reads and writes files, so it never runs on the GUI thread. ``run_repo_call`` shows a modal
progress window (Get, Send, Join, Share); ``run_in_background`` is quiet (the review window). With
``utils.app_mode.headless`` both run the call inline. A refusal (``RepoError``) reaches the user as its message.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple

from PyQt6 import sip
from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QMessageBox

from components.companion.background_call import CompanionCallWorker, run_companion_call
from core.collab.repo import store
from core.collab.repo.rows import Cancelled, RepoError, never, same_login
from core.i18n import tr
from utils import app_mode
from utils.logging_utils import log_error, log_info


@dataclass
class Context:
    """The shared project as the worker sees it."""

    project_dir: Path
    repo: Path
    login: str


def title() -> str:
    return tr("Shared Translation")


class WriteGuard:
    """Tells a worker's runner whether the first write has started.

    A cancel before that stops the worker with nothing written; after it the cancel is ignored, so the result
    (what was written) is always reported."""

    def __init__(self) -> None:
        self.writing = False

    def begin_write(self, cancelled: Callable[[], bool]) -> None:
        """Call right before the first write of an operation."""
        if cancelled():
            raise Cancelled(tr("Cancelled. Nothing was written."))
        self.writing = True


def notify(mw: Any, text: str, warning: bool = False, detail: str = "") -> None:
    """Tell the user something, with optional details. Headless runs show nothing (tests replace this function)."""
    if app_mode.headless:
        log_info(f"Shared translation: {text} {detail}")
        return
    box = QMessageBox(QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Information, title(), text,
                      QMessageBox.StandardButton.Ok, mw)
    if detail:
        box.setDetailedText(detail)
    box.exec()


def confirm(parent: Any, text: str) -> bool:
    """Ask a yes/no question. Headless runs have nobody to ask and go on (tests replace this function)."""
    if app_mode.headless:
        return True
    return QMessageBox.question(parent, title(), text) == QMessageBox.StandardButton.Yes


def open_project(mw: Any) -> Optional[Tuple[Any, Path]]:
    """``(project, project folder)`` of the open project, or ``None``."""
    manager = getattr(mw, "project_manager", None)
    project, folder = getattr(manager, "project", None), getattr(manager, "project_dir", None)
    return (project, Path(folder)) if project is not None and folder else None


def is_shared(project_dir: Path) -> bool:
    """One ``stat`` for the menu; the file itself is read in a worker."""
    return (Path(project_dir) / "collab" / "config.json").is_file()


def load_context(project_dir: Path) -> Context:
    """Worker side: the repo folder and login of a shared project, or a refusal."""
    config = store.read_config(project_dir)
    if not config or not config["repo"]:
        raise RepoError(tr("This project is not shared. Use Share Project… or Join a Translation… first."))
    return Context(Path(project_dir), Path(config["repo"]), config["login"])


def file_role(members: List[store.Member], login: str) -> str:
    """The role of ``login`` as ``members.json`` spells it (``owner``, ``moderator``, ...)."""
    for member in members:
        if same_login(member.login, login):
            return member.role
    raise RepoError(tr("The login '{login}' is not in the member list of this project.").format(login=login))


def profile_login() -> str:
    """The login of this profile: the room participant name, unless the user set a shared-translation login."""
    from handlers.collab_handler import load_settings
    settings = load_settings()
    return str(settings.get("shared_login") or settings.get("name") or "")


def remember_login(login: str) -> None:
    from handlers.collab_handler import save_settings
    save_settings(shared_login=login)


def _guard(work: Callable[[Callable[[], bool]], Any]) -> Callable[[Callable[[], bool]], Tuple[bool, Any]]:
    def call(cancelled: Callable[[], bool]) -> Tuple[bool, Any]:
        try:
            return True, work(cancelled)
        except RepoError as exc:
            return False, str(exc)
    return call


def _inline(call: Callable[[Callable[[], bool]], Any], on_result: Callable[[Any], None]) -> None:
    try:
        result = call(never)
    except Exception as exc:
        log_error(f"Shared translation: the operation failed: {exc}", exc_info=True)
        result = None
    on_result(result)


def run_repo_call(mw: Any, work: Callable[[Callable[[], bool]], Any], on_done: Callable[[Any], None],
                  label: str, guard: Optional[WriteGuard] = None) -> None:
    """Run ``work(cancelled)`` in a thread behind a cancellable progress window; ``on_done(value)`` on success.

    With a ``guard``, a cancel after the worker started writing is ignored and the result is reported."""
    def done(result: Any) -> None:
        if result is None:
            notify(mw, tr("The operation failed; see the log."), True)
        elif result[0]:
            on_done(result[1])
        else:
            notify(mw, result[1], True)

    call = _guard(work)
    if app_mode.headless:
        _inline(call, done)
    else:
        run_companion_call(mw, call, done, label=label, title=title(),
                           keep_result=(lambda: guard.writing) if guard else None)


def run_in_background(owner: QObject, work: Callable[[Callable[[], bool]], Any],
                      on_result: Callable[[bool, Any], None]) -> Optional[CompanionCallWorker]:
    """No progress window. ``on_result(ok, value_or_message)`` runs on the GUI thread, unless ``owner`` is gone.

    The caller keeps the returned worker (``None`` when headless) and hands it to ``safe_shutdown_thread`` when
    its window closes; ``work`` sees the interruption through ``cancelled()``."""
    def done(result: Any) -> None:
        if sip.isdeleted(owner):
            return
        on_result(*(result if result is not None else (False, tr("The operation failed; see the log."))))

    call = _guard(work)
    if app_mode.headless:
        _inline(call, done)
        return None
    worker = CompanionCallWorker(call)
    worker.finished_with_result.connect(done)
    worker.finished.connect(worker.deleteLater)
    worker.start()
    return worker
