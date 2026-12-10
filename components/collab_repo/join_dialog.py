"""Join a Translation…: a member picks the access package, the repo folder and a new project folder.

The import runs in a worker (``core.collab.repo.package.import_package``); the created project then opens through the
normal open-project route, which builds its blocks on first open like any new project.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from components.collab_repo import session
from core import project_assets
from core.collab.repo import package
from core.collab.repo.rows import RepoError, sanitize_login
from core.i18n import tr
from utils.logging_utils import log_warning


def missing_assets(imported: package.Imported) -> str:
    """Worker side: a line naming the game's fonts and textures that the new project lacks (empty: none, or unknown).

    The check never fails the join: a plugin that cannot be loaded here says nothing."""
    try:
        from core.project_library.plugin_facts import default_load_rules
        holder = SimpleNamespace(project_manager=SimpleNamespace(
            project_dir=str(imported.project_dir), project=SimpleNamespace(metadata=imported.metadata)))
        rules = default_load_rules(imported.plugin, holder)
        entries = project_assets.check(rules.get_font_sources(), rules.get_texture_sources(), imported.metadata,
                                       imported.settings, imported.project_dir)
    except Exception as exc:
        log_warning(f"Shared translation: the fonts and textures were not checked: {exc}")
        return ""
    return project_assets.missing_text(entries)


def _picker(parent: QWidget, choose) -> tuple:
    field = QLineEdit(parent)
    button = QPushButton(tr("Choose…"), parent)
    button.clicked.connect(lambda: choose(field))
    row = QHBoxLayout()
    row.addWidget(field)
    row.addWidget(button)
    return field, row


class JoinDialog(QDialog):
    def __init__(self, mw: Any):
        super().__init__(mw)
        self._mw = mw
        self.setWindowTitle(tr("Join a Translation"))
        self.resize(560, 260)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.login = QLineEdit(session.profile_login(), self)
        self.package, package_row = _picker(self, self._choose_package)
        self.repo, repo_row = _picker(self, self._choose_folder)
        self.target, target_row = _picker(self, self._choose_folder)
        form.addRow(tr("Your login"), self.login)
        form.addRow(tr("Package file"), package_row)
        form.addRow(tr("Repo folder"), repo_row)
        form.addRow(tr("New project folder"), target_row)
        layout.addLayout(form)
        layout.addWidget(QLabel(tr("The project folder must be new or empty."), self))
        bottom = QHBoxLayout()
        bottom.addStretch()
        join = QPushButton(tr("Join"), self)
        join.clicked.connect(self.join)
        bottom.addWidget(join)
        layout.addLayout(bottom)

    def _choose_package(self, field: QLineEdit) -> None:
        name, _ = QFileDialog.getOpenFileName(self, tr("Package file"), field.text(), tr("Access package (*.zip)"))
        if name:
            field.setText(name)

    def _choose_folder(self, field: QLineEdit) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Folder"), field.text())
        if folder:
            field.setText(folder)

    def join(self) -> None:
        try:
            login = sanitize_login(self.login.text())
            if not (self.package.text().strip() and self.repo.text().strip() and self.target.text().strip()):
                raise RepoError(tr("Fill in the package file, the repo folder and the new project folder."))
        except RepoError as exc:
            session.notify(self, str(exc), True)
            return
        package_file, repo, target = (Path(f.text().strip()) for f in (self.package, self.repo, self.target))
        def work(cancelled):
            imported = package.import_package(package_file, target, repo, login, cancelled)
            return imported, missing_assets(imported)

        session.run_repo_call(self._mw, work, lambda done: self._joined(*done, login), tr("Importing the package…"))

    def _joined(self, imported: package.Imported, missing: str, login: str) -> None:
        session.remember_login(login)
        if missing:
            session.notify(self._mw, tr("The project was created.") + " " + missing, True)
        self.accept()
        opener = getattr(getattr(self._mw, "project_action_handler", None), "_open_recent_project", None)
        if callable(opener):
            opener(str(imported.project_file))


def join_translation(mw: Any) -> None:
    if session.refuse_if_busy(mw):
        return
    JoinDialog(mw).exec()
