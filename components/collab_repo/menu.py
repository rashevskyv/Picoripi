"""Tools → Shared Translation: the five actions, the two automatic switches, and which actions the open project allows."""
from __future__ import annotations

from functools import partial
from typing import Any, Dict

from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QMenu

from components.collab_repo import session
from components.collab_repo.auto import AutoSync, SETTING_GET, SETTING_SEND
from components.collab_repo.join_dialog import join_translation
from components.collab_repo.review_window import open_review
from components.collab_repo.share_dialog import share_project
from components.collab_repo.sync import get_changes, send_changes
from core.i18n import tr


def install_menu(mw: Any, tools_menu: QMenu) -> QMenu:
    """Add the submenu to ``tools_menu``; ``mw.shared_actions`` maps a short name to each action."""
    menu = tools_menu.addMenu(tr("Shared Translation"))
    entries = (("share", tr("Share Project…"), share_project), ("join", tr("Join a Translation…"), join_translation),
               ("get", tr("Get Changes"), get_changes), ("send", tr("Send My Changes"), send_changes),
               ("review", tr("To Review…"), open_review))
    actions: Dict[str, QAction] = {}
    for name, text, handler in entries:
        action = menu.addAction(text)
        action.triggered.connect(lambda _checked=False, run=handler: run(mw))
        actions[name] = action
    mw.shared_menu, mw.shared_actions = menu, actions
    auto = mw.shared_auto = AutoSync(mw)
    mw.shared_switches = {}
    menu.addSeparator()
    for name, text, on in ((SETTING_SEND, tr("Send Changes on Save"), auto.send_on),
                           (SETTING_GET, tr("Get Changes Automatically (every 5 minutes)"), auto.get_on)):
        action = menu.addAction(text)
        action.setCheckable(True)
        action.setChecked(on)
        action.toggled.connect(lambda checked, key=name: auto.set_option(key, checked))
        mw.shared_switches[name] = action
    menu.aboutToShow.connect(partial(refresh, mw))
    refresh(mw)
    return menu


def refresh(mw: Any) -> None:
    """Share needs an open project; Get, Send and To Review need one that is linked to a repo folder.

    The core stays the authority on roles: a refused role gets the core's message when it acts."""
    found = session.open_project(mw)
    linked = found is not None and session.is_shared(found[1])
    idle = not session.busy(mw)                  # one repo operation at a time
    for name in ("share", "join"):
        mw.shared_actions[name].setEnabled(idle and (found is not None or name == "join"))
    for name in ("get", "send", "review"):
        mw.shared_actions[name].setEnabled(linked and idle)
    auto = getattr(mw, "shared_auto", None)
    if auto is not None:
        auto.update()
