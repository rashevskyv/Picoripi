"""Share Project…: the owner chooses the repo folder and the members, checks that the game's fonts and textures are in
the project (and copies them in), then creates the access package.

Create runs in a worker. A repo folder that is not initialised gets Publish revision 1 first. One that is gets a
Publish only when the owner changed the member list or the repository addresses; the message says which happened.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PyQt6 import sip
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from components.collab_repo import session
from components.collab_repo.sync import save_then
from core import project_assets
from core.collab.repo import merge, package, store
from core.collab.repo.rows import RepoError, build_index, sanitize_login, take_snapshot
from core.i18n import tr
from utils.thread_utils import safe_shutdown_thread
from core.collab.repo.store import Member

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
            self.add_row(member.login, member.role, member.id)

    def add_row(self, login: str = "", role: str = "translator", member_id: Any = None) -> None:
        row = self.rowCount()
        self.insertRow(row)
        item = QTableWidgetItem(login)
        item.setData(Qt.ItemDataRole.UserRole, member_id)         # the GitHub id survives an edit of the table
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
            member_id = self.item(row, 0).data(Qt.ItemDataRole.UserRole) if self.item(row, 0) else None
            out.append(Member(login, "owner" if combo is None else str(combo.currentData()), member_id))
        return out


@dataclass
class CreatePlan:
    """What Create will do, worked out without a write. ``publish`` is ``None`` when the repo folder is up to date."""

    spec: Dict[str, Any]
    publish: Optional[merge.PublishPlan]
    old_revision: Optional[int]                  # ``None``: the repo folder is not initialised yet
    texts_ahead: bool = False                    # the project has texts that the repo folder does not have


def _nested(a: Path, b: Path) -> bool:
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def check_repo_folder(repo: Path, project: Any, project_dir: Path) -> None:
    """A repo folder is empty (or missing), or it already is a repo folder; it never overlaps the project's folders."""
    meta = getattr(project, "metadata", None) or {}
    here = repo.resolve()
    for folder in (project_dir, meta.get("source_path"), meta.get("translation_path")):
        if folder and _nested(here, Path(folder).resolve()):
            raise RepoError(tr("The repo folder '{repo}' and the folder '{folder}' of the project overlap. "
                               "Choose a separate folder.").format(repo=repo, folder=folder))
    if repo.is_file():
        raise RepoError(tr("The repo folder is a file."))
    if repo.is_dir() and not (repo / "collab.json").is_file() and any(repo.iterdir()):
        raise RepoError(tr("The folder '{repo}' is not empty and is not a repo folder. Choose an empty folder."
                           ).format(repo=repo))


def plan_create(project: Any, project_dir: Path, snapshot: Any, names: Any, spec: Dict[str, Any],
                cancelled) -> CreatePlan:
    """Worker: check the repo folder and work out the Publish it needs. Writes nothing."""
    repo, login = Path(spec["repo"]), spec["login"]
    index = build_index(names, snapshot.data, cancelled)
    # The project id is not compared: a project file without one gets a new id at every load. The fingerprint of
    # the game text decides whether a repo folder belongs to this project.
    meta = {"id": getattr(project, "id", "") or "", "name": project.name, "plugin": project.plugin_name or ""}
    members: List[Member] = spec["members"]
    store.check_members(members)
    if members[0].login.lower() != login.lower() or members[0].role != "owner":
        raise RepoError(tr("The first member must be the owner."))
    check_repo_folder(repo, project, project_dir)
    if not (repo / "collab.json").is_file():
        plan = merge.plan_publish(snapshot, index, session.file_role(members, login), members, meta, None, {},
                                  store.Decisions(), cancelled)
        plan.collab["repos"] = spec["repos"]
        return CreatePlan(spec, plan, None)
    old, old_members = store.read_collab(repo), store.read_members(repo)
    if next(m for m in old_members if m.role == "owner").login.lower() != login.lower():
        raise RepoError(tr("This repo folder belongs to another owner."))
    if old["source_fingerprint"] != index.fingerprint():
        raise RepoError(tr("This repo folder belongs to another project. Choose an empty folder or the folder "
                           "of this project."))
    plan = merge.plan_publish(snapshot, index, session.file_role(old_members, login), members, meta, old,
                              store.read_reviews(repo), store.read_decisions(project_dir), cancelled)
    plan.collab["repos"] = spec["repos"]
    texts_ahead = plan.base.files != store.main_values(store.read_main(repo, cancelled))
    same_members = sorted((m.login.lower(), m.role) for m in old_members) == sorted(
        (m.login.lower(), m.role) for m in members)
    publish = plan if texts_ahead or not same_members or old["repos"] != spec["repos"] else None
    return CreatePlan(spec, publish, old["revision"], texts_ahead)


def write_create(project: Any, project_dir: Path, plan: CreatePlan, cancelled, guard: session.WriteGuard) -> str:
    """Worker: the Publish of ``plan`` (if any), the link to the repo folder and the package. Returns what was done."""
    spec = plan.spec
    repo = Path(spec["repo"])
    now = store.read_collab(repo)["revision"] if (repo / "collab.json").is_file() else None
    if now != plan.old_revision:
        raise RepoError(tr("The repo folder changed meanwhile. Create the package again."))
    guard.begin_write(cancelled)                 # the first write of this operation
    if plan.publish is not None:
        merge.write_publish(repo, project_dir, plan.publish)
        revision = plan.publish.collab["revision"]
        done = (tr("The repo folder was empty: published revision 1.") if plan.old_revision is None
                else tr("Published revision {revision}.").format(revision=revision))
    else:
        done = tr("The repo folder is at revision {revision}; nothing changed, so nothing was published.").format(
            revision=plan.old_revision)
    store.write_config(project_dir, str(repo), spec["login"])
    collab = store.read_collab(repo)
    base = store.Base(collab["revision"], store.main_values(store.read_main(repo, cancelled)))
    try:
        package.export_package(spec["target"], project, project_dir, collab, base, cancelled)
    except RepoError as exc:                     # the repo folder was already written: say what was done
        raise RepoError(tr("{done} The package was not created: {reason}").format(done=done, reason=exc)) from exc
    return tr("{done} The package {name} is ready. Do not publish it.").format(done=done, name=Path(spec["target"]).name)


class ShareDialog(QDialog):
    def __init__(self, mw: Any, project: Any, project_dir: Path):
        super().__init__(mw)
        self._mw, self._project, self._dir = mw, project, project_dir
        self.setWindowTitle(tr("Share Project"))
        self.resize(640, 640)
        layout = QVBoxLayout(self)
        name = QLabel(project.name, self)
        name.setTextFormat(Qt.TextFormat.PlainText)
        bold = name.font()
        bold.setBold(True)
        name.setFont(bold)
        layout.addWidget(name)
        form = QFormLayout()
        self.login = QLineEdit(session.profile_login(), self)
        self._login_edited = False
        self.login.textEdited.connect(self._mark_login_edited)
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
        layout.addWidget(QLabel(tr("Fonts and textures"), self))
        self.assets_summary = QLabel("", self)
        self.assets_summary.setWordWrap(True)
        layout.addWidget(self.assets_summary)
        self.assets_table = QTableWidget(0, 2, self)             # only the files that need attention
        self.assets_table.setHorizontalHeaderLabels([tr("Name"), tr("Problem")])
        self.assets_table.horizontalHeader().setStretchLastSection(True)
        self.assets_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.assets_table.setMaximumHeight(130)
        self.assets_table.hide()
        layout.addWidget(self.assets_table)
        asset_buttons = QHBoxLayout()
        self.copy_button = QPushButton(tr("Copy into the Project"), self)
        self.copy_button.clicked.connect(self.copy_assets)
        find = QPushButton(tr("Find in Folder…"), self)
        find.clicked.connect(self._find_in_folder)
        self.update_button = QPushButton(tr("Update from the Game Folders"), self)
        self.update_button.clicked.connect(self.update_assets)
        asset_buttons.addWidget(self.copy_button)
        asset_buttons.addWidget(self.update_button)
        asset_buttons.addWidget(find)
        asset_buttons.addStretch()
        layout.addLayout(asset_buttons)
        warning = QLabel(tr("Do not publish this file. API keys never enter the package."), self)
        warning.setStyleSheet("color: #c9a13b;")
        layout.addWidget(warning)
        bottom = QHBoxLayout()
        bottom.addStretch()
        self.create_button = QPushButton(tr("Create Package…"), self)
        self.create_button.clicked.connect(self.create)
        bottom.addWidget(self.create_button)
        layout.addLayout(bottom)
        self._entries: List[project_assets.Entry] = []
        self._picked: List[Tuple[str, str]] = []     # (folder, translated folder) the user picked with "Find in Folder…"
        self._assets_workers: List[Any] = []         # every quiet worker that may still run
        self._assets_generation = 0                  # an older worker's list never replaces a newer one
        self._fill_from_repo()
        self.refresh_assets()

    # ------------------------------------------------------------------ fonts and textures
    def _start_quiet(self, work: Callable[[Callable[[], bool]], Any], on_result: Callable[[bool, Any], None]) -> None:
        """Run ``work`` in a quiet worker and keep it, so ``done`` can stop every one that still runs."""
        worker = session.run_in_background(self, work, on_result)
        self._assets_workers = [w for w in self._assets_workers if not sip.isdeleted(w) and w.isRunning()]
        if worker is not None:
            self._assets_workers.append(worker)

    def _entries_work(self) -> Callable[[Callable[[], bool]], Any]:
        """Worker: the check of the fonts and textures, with the game folders to compare with."""
        mw, project, project_dir, picked = self._mw, self._project, self._dir, list(self._picked)

        def work(_cancelled):
            rules = getattr(mw, "current_game_rules", None)
            return session.asset_entries(rules, project, project_dir, session.search_roots(rules, project_dir, picked))
        return work

    def refresh_assets(self) -> None:
        """List what the game's fonts and textures are (a quiet worker: it only looks at folders and files)."""
        self._assets_generation += 1
        generation = self._assets_generation
        for worker in self._assets_workers:
            if not sip.isdeleted(worker):
                worker.requestInterruption()
        self._start_quiet(self._entries_work(), lambda ok, value: self._assets_listed(ok, value, generation))

    def _assets_listed(self, ok: bool, value: Any, generation: int) -> None:
        if not ok or generation != self._assets_generation:
            return
        self._entries = value
        words = {project_assets.OUTSIDE: tr("outside the project"),
                 project_assets.MISSING: tr("missing"), project_assets.DIFFERS: tr("differs from the game folder"),
                 project_assets.LINKED: tr("is a link, not a file; copy the file into the project")}
        bad = [e for e in value if e.status != project_assets.INSIDE]
        self.assets_table.setRowCount(0)
        for entry in bad:
            row = self.assets_table.rowCount()
            self.assets_table.insertRow(row)
            self.assets_table.setItem(row, 0, QTableWidgetItem(entry.label))
            self.assets_table.setItem(row, 1, QTableWidgetItem(words[entry.status]))
        self.assets_table.setVisible(bool(bad))
        if not value:
            self.assets_summary.setText(tr("This game has no fonts or textures to share."))
        elif not bad:
            self.assets_summary.setText(tr("✓ All {count} fonts and textures are in the project.").format(count=len(value)))
        else:
            self.assets_summary.setText(tr("{bad} of {count} fonts and textures need attention.").format(
                bad=len(bad), count=len(value)))

    def copy_assets(self) -> None:
        """Copy the files that are outside the project or missing into it, from the plugin's search roots and the
        folders the user picked. Never overwrites."""
        mw, project, project_dir, picked = self._mw, self._project, self._dir, list(self._picked)

        def work(cancelled):
            rules = getattr(mw, "current_game_rules", None)
            entries = session.asset_entries(rules, project, project_dir)
            roots = session.search_roots(rules, project_dir, picked)
            return project_assets.collect(entries, dict(project.metadata), roots, project_dir, cancelled)

        session.run_repo_call(mw, work, self._copied, tr("Copying fonts and textures…"))

    def update_assets(self) -> None:
        """Replace the project's copies that differ from the game folders (one question first)."""
        session.run_repo_call(self._mw, self._entries_work(), self._ask_update, tr("Comparing with the game folders…"))

    def _ask_update(self, entries: List[project_assets.Entry]) -> None:
        differing = [e for e in entries if e.status == project_assets.DIFFERS]
        if not differing:
            session.notify(self, tr("The project's fonts and textures are the same as in the game folders."))
            return
        if not session.confirm(
                self, tr("{count} fonts or textures differ from the game folders. Replace the project's copies "
                         "with the game folder files? Edits made to the project's copies will be lost.").format(
                    count=len(differing))):
            return
        guard = session.WriteGuard()       # a cancel before the first file stops with nothing written; later it is ignored
        session.run_repo_call(
            self._mw,
            lambda cancelled: project_assets.update_from_roots(differing, cancelled, lambda: guard.begin_write(cancelled)),
            self._updated, tr("Updating fonts and textures…"), guard)

    def _updated(self, report: project_assets.Report) -> None:
        text = tr("Replaced {count} files of the project with the game folder files.").format(count=len(report.copied))
        if report.failed:
            text += " " + tr("{count} files could not be replaced.").format(count=len(report.failed))
        if report.stopped:
            text += " " + tr("Stopped before the end.")
        session.notify(self, text, bool(report.failed or report.stopped), "\n".join(report.failed))
        self.refresh_assets()

    def _copied(self, report: project_assets.Report) -> None:
        for key, value in report.settings.items():
            setattr(self._mw, key, value)
            settings = self._project.metadata.get("settings")
            if isinstance(settings, dict):
                settings[key] = value
        if report.settings:         # a disk write on a worker; it reads no main-window state
            changes, folder = dict(report.settings), self._dir
            self._start_quiet(lambda _cancelled: session.write_project_settings(folder, changes), self._settings_saved)
        text = tr("Copied {count} files into the project.").format(count=len(report.copied))
        if report.missing:
            text += " " + tr("Still missing: {names}.").format(names=", ".join(report.missing[:5]))
        session.notify(self, text, warning=bool(report.missing))
        self.refresh_assets()

    def _settings_saved(self, ok: bool, value: Any) -> None:
        if not ok:
            session.notify(self, str(value), True)

    def _find_in_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Folder with the game's files"))
        if not folder:
            return
        translated = ""
        if session.confirm(self, tr("Is there a folder with the translated copies of these files?")):
            translated = QFileDialog.getExistingDirectory(self, tr("Folder with the translated files"))
        self.add_search_folder(folder, translated)

    def add_search_folder(self, folder: str, translated: str = "") -> None:
        self._picked.append((folder, translated))       # its subfolders are read in the worker
        self.copy_assets()

    def _fill_from_repo(self) -> None:
        """The members of a repo folder that already exists (else only the owner row)."""
        self.members.set_members([Member(self.login.text().strip() or "owner", "owner")])
        self._worker = None
        if session.is_shared(self._dir):
            self._worker = session.run_in_background(self, self._read_link, self._linked, self._mw)

    def _read_link(self, _cancelled):
        ctx = session.load_context(self._dir)
        return ctx, store.read_collab(ctx.repo), store.read_members(ctx.repo)

    def _linked(self, ok: bool, value: Any) -> None:
        if not ok:
            return
        ctx, collab, members = value
        # What the user already typed is kept: a field is filled only while it is still empty.
        for field, text in ((self.repo, str(ctx.repo)), (self.translation_repo, collab["repos"]["translation"]),
                            (self.patch_1, collab["repos"]["patch_gc"]), (self.patch_2, collab["repos"]["patch_hd"])):
            if not field.text().strip():
                field.setText(text)
        if not self._login_edited:
            self.login.setText(ctx.login)
        if self.members.rowCount() <= 1:
            self.members.set_members(members)

    def _mark_login_edited(self, _text: str) -> None:
        self._login_edited = True

    def done(self, result: int) -> None:
        if self._worker is not None and not sip.isdeleted(self._worker):
            if self._worker.isRunning():
                session.set_busy(self._mw, False)          # its result will not come
            safe_shutdown_thread(self._worker, self._worker, timeout_ms=1000)
        for worker in self._assets_workers:                    # every one, not only the newest; none holds a busy flag
            if not sip.isdeleted(worker):
                safe_shutdown_thread(worker, worker, timeout_ms=1000)
        super().done(result)

    def _browse_repo(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Repo folder"), self.repo.text())
        if folder:
            self.repo.setText(folder)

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
                          "patch_hd": self.patch_2.text().strip()}}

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
        # The check of the fonts and textures runs now, in a worker: the list on screen may still be empty.
        session.run_repo_call(self._mw, self._entries_work(), lambda entries: self._create_after_check(spec, entries),
                              tr("Checking fonts and textures…"))

    def _create_after_check(self, spec: Dict[str, Any], entries: List[project_assets.Entry]) -> None:
        """One question for everything that makes the package differ from the game folders, then save and create."""
        missing = sum(1 for e in entries if e.status in project_assets.NOT_IN_PROJECT)
        differ = sum(1 for e in entries if e.status == project_assets.DIFFERS)
        problems = []
        if missing:
            problems.append(tr("{count} fonts or textures of the game are not in the project, so the members will "
                               "not get them.").format(count=missing))
        if differ:
            problems.append(tr("{count} fonts or textures of the project differ from the game folders, so the "
                               "members will get the project's copies.").format(count=differ))
        if problems and not session.confirm(self, " ".join(problems) + " " + tr("Create the package anyway?")):
            return
        session.remember_login(spec["login"])
        save_then(self._mw, lambda: self._create(spec),        # the package zips the files on disk
                  tr("The project could not be saved, so the package was not created."))

    def _create(self, spec: Dict[str, Any]) -> None:
        """Step 1 in a worker: the plan, no write. Step 2 (``_planned``) asks if the project is ahead, then writes."""
        snapshot, names = take_snapshot(self._mw)
        project, project_dir = self._project, self._dir
        session.run_repo_call(
            self._mw, lambda cancelled: plan_create(project, project_dir, snapshot, names, spec, cancelled),
            self._planned, tr("Checking the repo folder…"))

    def _planned(self, plan: CreatePlan) -> None:
        if plan.texts_ahead and plan.publish is not None and not session.confirm(
                self, tr("The repo folder is at revision {revision}. Your project has texts that are not published "
                         "yet. Creating the package publishes revision {next} first.").format(
                    revision=plan.old_revision, next=plan.publish.collab["revision"])):
            return
        project, project_dir, guard = self._project, self._dir, session.WriteGuard()
        session.run_repo_call(
            self._mw, lambda cancelled: write_create(project, project_dir, plan, cancelled, guard),
            self._created, tr("Creating the package…"), guard)

    def _created(self, message: str) -> None:
        session.notify(self._mw, message)
        self.accept()


def share_project(mw: Any) -> None:
    found = session.open_project(mw)
    if found is None:
        session.notify(mw, tr("Open a project first."))
        return
    if session.refuse_if_busy(mw):
        return
    ShareDialog(mw, *found).exec()
