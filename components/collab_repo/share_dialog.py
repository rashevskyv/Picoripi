"""Share Project…: the owner chooses the repo folder, the members and the extra folders, then creates the access package.

Create runs in a worker. A repo folder that is not initialised gets Publish revision 1 first. One that is gets a
Publish only when the owner changed the member list or the repository addresses; the message says which happened.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from components.collab_repo import session
from components.collab_repo.sync import flush_editor
from core.collab.repo import merge, package, store
from core.collab.repo.rows import RepoError, build_index, sanitize_login, take_snapshot
from core.i18n import tr
from core.collab.repo.store import Member

ASSIGNABLE = ("moderator", "translator", "observer")


def role_names() -> Dict[str, str]:
    return {"moderator": tr("moderator"), "translator": tr("translator"), "observer": tr("observer")}


def make_role_combo(role: str) -> QComboBox:
    combo = QComboBox()
    for value, label in role_names().items():
        combo.addItem(label, value)
    combo.setCurrentIndex(max(0, combo.findData(role)))
    return combo


class MembersTable(QTableWidget):
    """Login and role per member. The first row is the owner and cannot be changed or removed."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(0, 2, parent)
        self.setHorizontalHeaderLabels([tr("Login"), tr("Role")])
        self.horizontalHeader().setStretchLastSection(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

    def set_members(self, members: Sequence[Member]) -> None:
        self.setRowCount(0)
        for member in sorted(members, key=lambda m: m.role != "owner"):
            self.add_row(member.login, member.role)

    def add_row(self, login: str = "", role: str = "translator") -> None:
        row = self.rowCount()
        self.insertRow(row)
        item = QTableWidgetItem(login)
        self.setItem(row, 0, item)
        if role == "owner":
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            label = QTableWidgetItem(tr("owner"))
            label.setFlags(label.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.setItem(row, 1, label)
        else:
            self.setCellWidget(row, 1, make_role_combo(role))

    def remove_selected(self) -> None:
        for row in sorted({i.row() for i in self.selectedIndexes()}, reverse=True):
            if row > 0:                                   # row 0 is the owner
                self.removeRow(row)

    def members(self) -> List[Member]:
        out = []
        for row in range(self.rowCount()):
            login = (self.item(row, 0).text() if self.item(row, 0) else "").strip()
            combo = self.cellWidget(row, 1)
            out.append(Member(login, "owner" if combo is None else str(combo.currentData())))
        return out


def create_package(project: Any, project_dir: Path, snapshot: Any, names: Any, spec: Dict[str, Any],
                   cancelled) -> str:
    """Worker: initialise or update the repo folder, then write the package. Returns what was done."""
    repo, login = Path(spec["repo"]), spec["login"]
    index = build_index(names, snapshot.data, cancelled)
    meta = {"id": getattr(project, "id", "") or "", "name": project.name, "plugin": project.plugin_name or ""}
    members: List[Member] = spec["members"]
    store.check_members(members)
    if members[0].login.lower() != login.lower() or members[0].role != "owner":
        raise RepoError(tr("The first member must be the owner."))
    done = ""
    if not (repo / "collab.json").is_file():
        plan = merge.plan_publish(snapshot, index, "owner", members, meta, None, {}, store.Decisions(), cancelled)
        plan.collab["repos"] = spec["repos"]
        merge.write_publish(repo, project_dir, plan)
        done = tr("The repo folder was empty: published revision 1.")
    else:
        old, old_members = store.read_collab(repo), store.read_members(repo)
        if next(m for m in old_members if m.role == "owner").login.lower() != login.lower():
            raise RepoError(tr("This repo folder belongs to another owner."))
        same_members = sorted((m.login.lower(), m.role) for m in old_members) == sorted(
            (m.login.lower(), m.role) for m in members)
        if same_members and old["repos"] == spec["repos"]:
            done = tr("The repo folder is at revision {revision}; nothing changed, so nothing was published.").format(
                revision=old["revision"])
        else:
            plan = merge.plan_publish(snapshot, index, "owner", members, meta, old, store.read_reviews(repo),
                                      store.read_decisions(project_dir), cancelled)
            plan.collab["repos"] = spec["repos"]
            merge.write_publish(repo, project_dir, plan)
            done = tr("The member list or the addresses changed: published revision {revision}.").format(
                revision=plan.collab["revision"])
    store.write_config(project_dir, str(repo), login)
    collab = store.read_collab(repo)
    base = store.Base(collab["revision"], store.main_values(store.read_main(repo, cancelled)))
    package.export_package(spec["target"], project, project_dir, collab, base, {"fonts": spec["extra"]}, cancelled)
    return tr("{done} The package {name} is ready. Do not publish it.").format(done=done, name=Path(spec["target"]).name)


class ShareDialog(QDialog):
    def __init__(self, mw: Any, project: Any, project_dir: Path):
        super().__init__(mw)
        self._mw, self._project, self._dir = mw, project, project_dir
        self.setWindowTitle(tr("Share Project"))
        self.resize(640, 640)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>%s</b>" % project.name, self))
        form = QFormLayout()
        self.login = QLineEdit(session.profile_login(), self)
        self.repo = QLineEdit(self)
        browse = QPushButton(tr("Choose…"), self)
        browse.clicked.connect(self._browse_repo)
        row = QHBoxLayout()
        row.addWidget(self.repo)
        row.addWidget(browse)
        self.translation_repo, self.patch_1, self.patch_2 = QLineEdit(self), QLineEdit(self), QLineEdit(self)
        form.addRow(tr("Your login"), self.login)
        form.addRow(tr("Repo folder (a local folder that stands in for the repository)"), row)
        form.addRow(tr("Translation repository"), self.translation_repo)
        form.addRow(tr("Patch repository 1"), self.patch_1)
        form.addRow(tr("Patch repository 2"), self.patch_2)
        layout.addLayout(form)
        layout.addWidget(QLabel(tr("Members"), self))
        self.members = MembersTable(self)
        layout.addWidget(self.members, 1)
        buttons = QHBoxLayout()
        add, remove = QPushButton(tr("Add member"), self), QPushButton(tr("Remove member"), self)
        add.clicked.connect(lambda: self.members.add_row())
        remove.clicked.connect(self.members.remove_selected)
        buttons.addWidget(add)
        buttons.addWidget(remove)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addWidget(QLabel(tr("Extra folders with fonts and text textures"), self))
        self.extra = QListWidget(self)
        self.extra.setMaximumHeight(80)
        layout.addWidget(self.extra)
        extra_buttons = QHBoxLayout()
        add_folder, remove_folder = QPushButton(tr("Add folder…"), self), QPushButton(tr("Remove folder"), self)
        add_folder.clicked.connect(self._add_folder)
        remove_folder.clicked.connect(lambda: [self.extra.takeItem(self.extra.row(i)) for i in self.extra.selectedItems()])
        extra_buttons.addWidget(add_folder)
        extra_buttons.addWidget(remove_folder)
        extra_buttons.addStretch()
        layout.addLayout(extra_buttons)
        warning = QLabel(tr("Do not publish this file. API keys never enter the package."), self)
        warning.setStyleSheet("color: #c9a13b;")
        layout.addWidget(warning)
        bottom = QHBoxLayout()
        bottom.addStretch()
        self.create_button = QPushButton(tr("Create Package…"), self)
        self.create_button.clicked.connect(self.create)
        bottom.addWidget(self.create_button)
        layout.addLayout(bottom)
        self._fill_from_repo()

    def _fill_from_repo(self) -> None:
        """The members of a repo folder that already exists (else only the owner row)."""
        self.members.set_members([Member(self.login.text().strip() or "owner", "owner")])
        if session.is_shared(self._dir):
            session.run_in_background(self, self._read_link, self._linked)

    def _read_link(self, _cancelled):
        ctx = session.load_context(self._dir)
        return ctx, store.read_collab(ctx.repo), store.read_members(ctx.repo)

    def _linked(self, ok: bool, value: Any) -> None:
        if not ok:
            return
        ctx, collab, members = value
        self.repo.setText(str(ctx.repo))
        self.login.setText(ctx.login)
        self.members.set_members(members)
        self.translation_repo.setText(collab["repos"]["translation"])
        self.patch_1.setText(collab["repos"]["patch_gc"])
        self.patch_2.setText(collab["repos"]["patch_hd"])

    def _browse_repo(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Repo folder"), self.repo.text())
        if folder:
            self.repo.setText(folder)

    def _add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Folder with fonts or text textures"))
        if folder:
            self.extra.addItem(folder)

    def _spec(self) -> Dict[str, Any]:
        """The form as a plain dict; a refusal (``RepoError``) names the field."""
        login = sanitize_login(self.login.text())
        if not self.repo.text().strip():
            raise RepoError(tr("Choose the repo folder."))
        members = self.members.members()
        members[0].login = login
        store.check_members(members)
        return {"login": login, "repo": self.repo.text().strip(), "members": members,
                "repos": {"translation": self.translation_repo.text().strip(), "patch_gc": self.patch_1.text().strip(),
                          "patch_hd": self.patch_2.text().strip()},
                "extra": [self.extra.item(i).text() for i in range(self.extra.count())]}

    def create(self) -> None:
        try:
            spec = self._spec()
        except RepoError as exc:
            session.notify(self, str(exc), True)
            return
        target, _ = QFileDialog.getSaveFileName(self, tr("Create Package…"), "", tr("Access package (*.zip)"))
        if not target:
            return
        spec["target"] = target if target.lower().endswith(".zip") else target + ".zip"
        session.remember_login(spec["login"])
        flush_editor(self._mw)
        snapshot, names = take_snapshot(self._mw)
        project, project_dir = self._project, self._dir
        session.run_repo_call(
            self._mw, lambda cancelled: create_package(project, project_dir, snapshot, names, spec, cancelled),
            self._created, tr("Creating the package…"))

    def _created(self, message: str) -> None:
        session.notify(self._mw, message)
        self.accept()


def share_project(mw: Any) -> None:
    found = session.open_project(mw)
    if found is None:
        session.notify(mw, tr("Open a project first."))
        return
    ShareDialog(mw, *found).exec()
