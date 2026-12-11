"""Shared translation, Qt layer: Get, Send, the review window, Share, Join and the worker lifecycle."""
import json
import sys
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import QDialog, QStatusBar, QWidget

from components.collab_repo import auto, join_dialog, menu, review_window, session, share_dialog, sync
from core.collab.repo import merge, store
from core.collab.repo.rows import BlockNames, Cancelled, build_index, take_snapshot, text_hash
from core.project_models import Project
from utils import app_mode, thread_utils

NAMES = [("Shared/message.msbt", "message"), ("Shared/message.msbt", "extra")]
ORIGINALS = [["Hello", "Secret original", "Bye"], ["One", "Two"]]
MEMBERS = [store.Member("boss", "owner"), store.Member("olena", "translator"),
           store.Member("taras", "moderator"), store.Member("watcher", "observer")]
META = {"id": "p1", "name": "Test", "plugin": "zelda_tww"}


class _Store:
    def __init__(self):
        self.data = [list(b) for b in ORIGINALS]
        self.edited_file_data = [[None] * len(b) for b in ORIGINALS]
        self.edited_data = {}
        self.unsaved_changes = False
        self.block_names = {str(i): name for i, (_f, name) in enumerate(NAMES)}
        self.physical_block_idx = -1


class _Processor:
    """Records every write and the revision ``base.json`` had at that moment."""

    def __init__(self, window):
        self.window, self.calls, self.base_at_apply, self.drift = window, [], [], {}

    def get_current_string_text(self, block, string):
        if (block, string) in self.drift:                       # a change made after the snapshot
            return self.drift[(block, string)], "edited_data (in-memory)"
        store_ = self.window.data_store
        text = store_.edited_data.get((block, string))
        return (text if text is not None else store_.data[block][string]), "x"

    def update_edited_data(self, block, string, text, action_type="TEXT_EDIT", skip_ui_refresh=False):
        self.calls.append((block, string, text, action_type))
        self.base_at_apply.append(store.read_base(self.window.project_dir).revision)
        self.window.data_store.edited_data[(block, string)] = text


class _Saver:
    """The app's save: ``save_data_action(ask_confirmation, on_finished_callback)``; fails when told to."""

    def __init__(self, window):
        self.window, self.ok, self.calls, self.base_at_save = window, True, 0, []

    def save_data_action(self, ask_confirmation=True, on_finished_callback=None):
        self.calls += 1
        self.base_at_save.append(store.read_base(self.window.project_dir).revision)
        if self.ok:
            self.window.project_saved.emit()           # as the app's save does, before it calls the callback
        on_finished_callback(self.ok)
        return self.ok


class _Navigation:
    def __init__(self):
        self.calls = []

    def navigate_to_physical_string(self, block, string):
        self.calls.append((block, string))
        return True


class Window(QWidget):
    """The parts of the main window the shared-translation code reads."""

    project_saved = pyqtSignal()

    def statusBar(self):
        if self._bar is None:
            self._bar = QStatusBar(self)
        return self._bar

    def __init__(self, folder: Path):
        super().__init__()
        self._bar = None
        self.project_dir = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.data_store = _Store()
        blocks = [SimpleNamespace(source_file=f, name=n) for f, n in NAMES]
        project = Project(name="Test", plugin_name="zelda_tww")
        project.blocks = blocks
        project.metadata.update({"source_path": str(folder / "src"), "translation_path": str(folder / "tr"),
                                 "is_directory_mode": True})
        (folder / "src").mkdir(exist_ok=True)
        (folder / "src" / "a.txt").write_text("orig", encoding="utf-8")
        self.project_manager = SimpleNamespace(project=project, project_dir=str(folder))
        self.block_to_project_file_map = {0: 0, 1: 1}
        self.data_processor = _Processor(self)
        self.navigation = self.list_selection_handler = _Navigation()
        self.saver = self.app_action_handler = _Saver(self)
        self.opened = []
        self.project_action_handler = SimpleNamespace(_open_recent_project=self.opened.append)
        self.refreshed = []
        self.ui_updater = SimpleNamespace(
            update_block_item_text_with_problem_count=self.refreshed.append, update_text_views=lambda: None)

    def edit(self, where, row, text):
        self.data_store.edited_data[(NAMES.index(where), row)] = text


@pytest.fixture(autouse=True)
def app_settings(monkeypatch):
    """The two switches are read from and written to a dict, never to the user's settings file."""
    from handlers import collab_handler
    stored = {}
    monkeypatch.setattr(collab_handler, "load_settings", lambda: dict(stored))
    monkeypatch.setattr(collab_handler, "save_settings", lambda **values: stored.update(values))
    return stored


@pytest.fixture
def said(monkeypatch):
    class Said(list):
        details = []

    said = Said()

    def notify(mw, text, warning=False, detail=""):
        said.append(text)
        said.details.append(detail)
    monkeypatch.setattr(session, "notify", notify)
    monkeypatch.setattr(session, "remember_login", lambda login: None)
    monkeypatch.setattr(session, "profile_login", lambda: "boss")
    return said


def make(qtbot, tmp_path, who, repo, login) -> Window:
    window = Window(tmp_path / who)
    qtbot.addWidget(window)
    store.write_config(window.project_dir, str(repo), login)
    return window


def core_publish(window, repo, members=MEMBERS, decisions=None):
    snapshot, names = take_snapshot(window)
    old = store.read_collab(repo) if (repo / "collab.json").exists() else None
    plan = merge.plan_publish(snapshot, build_index(names, snapshot.data), "owner", members, META, old,
                              store.read_reviews(repo), decisions or store.Decisions())
    merge.write_publish(repo, window.project_dir, plan)
    return plan


@pytest.fixture
def world(qtbot, tmp_path, said):
    """Owner and member on the same game text, a published revision 1, the member at its base."""
    repo = tmp_path / "repo"
    owner = make(qtbot, tmp_path, "owner", repo, "boss")
    core_publish(owner, repo)
    member = make(qtbot, tmp_path, "member", repo, "olena")
    store.write_base(member.project_dir, store.Base(1, store.main_values(store.read_main(repo))))
    return SimpleNamespace(repo=repo, owner=owner, member=member, said=said, tmp=tmp_path)


# ------------------------------------------------------------------ Get

def test_get_applies_the_shared_text_and_writes_the_base_only_after(world):
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)

    sync.get_changes(world.member)

    assert world.member.data_processor.calls == [(0, 0, "Привіт", "SHARED_TRANSLATION")]
    assert world.member.data_processor.base_at_apply == [1]          # the old base while the text went in
    assert store.read_base(world.member.project_dir).revision == 2    # the new one afterwards
    assert world.member.refreshed == [0] and "1 texts taken" in world.said[-1]


def test_cancelling_the_conflict_window_changes_nothing(world, monkeypatch):
    world.owner.edit(NAMES[0], 0, "Їх")
    core_publish(world.owner, world.repo)
    world.member.edit(NAMES[0], 0, "Моє")

    class Dialog:
        def __init__(self, conflicts, parent, **labels):
            self.labels = labels

        def exec(self):
            return QDialog.DialogCode.Rejected
    monkeypatch.setattr(sync, "StringConflictDialog", Dialog)

    sync.get_changes(world.member)

    assert world.member.data_processor.calls == []
    assert store.read_base(world.member.project_dir).revision == 1 and world.said == []


@pytest.mark.parametrize("take_shared", [True, False])
def test_a_conflict_is_decided_per_row(world, monkeypatch, take_shared):
    world.owner.edit(NAMES[0], 0, "Їх")
    core_publish(world.owner, world.repo)
    world.member.edit(NAMES[0], 0, "Моє")
    seen = {}

    class Dialog:
        def __init__(self, conflicts, parent, **labels):
            self.conflicts = conflicts
            seen["labels"] = labels

        def exec(self):
            return QDialog.DialogCode.Accepted

        def phone_keys(self):
            return {c.key for c in self.conflicts} if take_shared else set()
    monkeypatch.setattr(sync, "StringConflictDialog", Dialog)

    sync.get_changes(world.member)

    assert world.member.data_processor.calls == ([(0, 0, "Їх", "SHARED_TRANSLATION")] if take_shared else [])
    assert seen["labels"]["keep_label"] == "Keep my text:" and seen["labels"]["take_label"] == "Take the shared text:"
    assert store.read_base(world.member.project_dir).revision == 2


def test_a_failed_apply_leaves_the_base_alone(world):
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)

    def broken(*_args, **_kwargs):
        raise RuntimeError("the data processor refused")
    world.member.data_processor.update_edited_data = broken

    sync.get_changes(world.member)

    assert store.read_base(world.member.project_dir).revision == 1
    assert "could not be applied" in world.said[-1]


# ------------------------------------------------------------------ Send

def test_send_writes_the_inbox_and_an_observer_is_refused(world, qtbot):
    world.member.edit(NAMES[0], 0, "Привіт")

    sync.send_changes(world.member)

    inbox = json.loads((world.repo / "inbox" / "olena.json").read_text(encoding="utf-8"))
    assert [(c["block"], c["row"], c["text"]) for c in inbox["changes"]] == [("0000", 0, "Привіт")]
    assert "Sent 1 changes" in world.said[-1]

    watcher = make(qtbot, world.tmp, "watcher", world.repo, "watcher")
    watcher.edit(NAMES[0], 1, "Нічого")
    sync.send_changes(watcher)
    assert world.said[-1] == "Your role may not send changes."
    assert not (world.repo / "inbox" / "watcher.json").exists()


# ------------------------------------------------------------------ To review

def _proposals(world):
    """olena proposes rows 0 (clean) and 2 (the owner changed it too: conflict) of the first block."""
    world.member.edit(NAMES[0], 0, "Привіт")
    world.member.edit(NAMES[0], 2, "Бувай")
    sync.send_changes(world.member)
    world.owner.edit(NAMES[0], 2, "Інакше")


def _open(world, qtbot, login="boss"):
    if login != "boss":
        store.write_config(world.owner.project_dir, str(world.repo), login)
    review_window.open_review(world.owner)
    window = world.owner.shared_review_window
    qtbot.addWidget(window)
    return window


def _select(window, row):
    window.table.selectRow(row)


def test_the_window_lists_clean_and_conflicting_rows_and_filters(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot)

    assert window.model.rowCount() == 2
    rows = [(window.model.data(window.model.index(r, 0)), window.model.data(window.model.index(r, 1)))
            for r in range(2)]
    assert rows == [("message · 1", "olena"), ("message · 3", "olena")]
    assert [window.model.data(window.model.index(r, 2)) for r in range(2)] == ["", "conflict"]
    assert window.model.data(window.model.index(0, 0), Qt.ItemDataRole.BackgroundRole) is None
    assert window.model.data(window.model.index(1, 0), Qt.ItemDataRole.BackgroundRole) is not None
    window.conflicts_only.setChecked(True)
    assert window.model.rowCount() == 1 and window.model.item_at(0).status == "conflict"
    _select(window, 0)
    assert window.detail["proposal"].toPlainText() == "Бувай" and window.detail["mine"].toPlainText() == "Інакше"
    assert window.detail["base"].toPlainText() == "Bye"


def test_a_long_text_is_shown_whole_in_the_detail_pane(world, qtbot):
    long = "слово " * 300
    world.member.edit(NAMES[0], 0, long)
    sync.send_changes(world.member)
    window = _open(world, qtbot)

    _select(window, 0)

    assert window.detail["proposal"].toPlainText() == long


def test_accept_applies_the_proposal_through_the_data_processor(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot)

    _select(window, 0)
    window.accept_button.click()

    assert world.owner.data_processor.calls == [(0, 0, "Привіт", "SHARED_TRANSLATION")]
    assert window.model.rowCount() == 1


def test_reject_stores_the_reason_and_edit_records_the_original_proposal(world, qtbot, monkeypatch):
    _proposals(world)
    window = _open(world, qtbot)
    monkeypatch.setattr(review_window.QInputDialog, "getText", lambda *a, **k: ("too rude", True))
    monkeypatch.setattr(review_window.QInputDialog, "getMultiLineText", lambda *a, **k: ("Здоров", True))

    _select(window, 0)
    window.reject_button.click()
    decisions = store.read_decisions(world.owner.project_dir)
    assert [(r.key, r.reason) for r in decisions.rejected["olena"]] == [(("Shared/message.msbt", "0000", 0), "too rude")]
    assert world.owner.data_processor.calls == []

    _select(window, 0)
    window.edit_button.click()
    assert world.owner.data_processor.calls == [(0, 2, "Здоров", "SHARED_TRANSLATION")]
    decisions = store.read_decisions(world.owner.project_dir)
    assert sorted(r.reason for r in decisions.rejected["olena"]) == ["Accepted with an edit.", "too rude"]
    assert window.model.rowCount() == 0


def test_a_double_click_jumps_the_editor_to_the_row(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot)

    window.table.doubleClicked.emit(window.model.index(1, 0))

    assert world.owner.navigation.calls == [(0, 2)]


def test_a_moderator_can_only_approve(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot, login="taras")

    assert window.accept_button.isHidden() and window.reject_button.isHidden()
    assert window.edit_button.isHidden() and window.publish_button.isHidden()
    assert window.publish_note.isHidden()           # the note belongs to the button the moderator does not have
    assert not window.approve_button.isHidden() and window.tabs.isTabVisible(1) is False
    _select(window, 0)
    window.approve_button.click()
    decisions = store.read_decisions(world.owner.project_dir)
    assert [(a.author, a.key[2]) for a in decisions.approvals] == [("olena", 0)]
    assert "taras" in window.model.item_at(0).approved_by
    assert world.owner.data_processor.calls == []


def test_publish_writes_main_and_bumps_the_revision(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot)
    _select(window, 0)
    window.accept_button.click()

    window.publish_button.click()

    assert store.read_collab(world.repo)["revision"] == 2
    assert store.read_main(world.repo)["Shared/message.msbt"]["0000"][0][1] == "Привіт"
    assert "Published revision 2" in world.said[-1]


def test_publish_with_nothing_new_says_so_and_leaves_the_repo_folder_alone(world, qtbot):
    window = _open(world, qtbot)
    before = {p: p.read_bytes() for p in world.repo.rglob("*") if p.is_file()}

    window.publish_button.click()

    assert world.said[-1] == "Nothing new to publish."
    assert store.read_collab(world.repo)["revision"] == 1
    assert {p: p.read_bytes() for p in world.repo.rglob("*") if p.is_file()} == before


def test_the_problems_column_is_filled_in_slices_for_shown_rows(world, qtbot):
    world.member.edit(NAMES[0], 0, "[Red] Привіт")
    sync.send_changes(world.member)
    window = _open(world, qtbot)
    index = window.model.index(0, review_window.PROBLEMS)

    assert window.model.data(index) == ""                 # not checked yet
    qtbot.waitUntil(lambda: "tags" in (window.model.data(index) or ""), timeout=3000)


def test_a_translator_cannot_review(world, qtbot):
    store.write_config(world.owner.project_dir, str(world.repo), "olena")

    review_window.open_review(world.owner)

    assert world.said[-1] == "Only the owner and the moderators review changes."


def test_closing_the_project_closes_the_review_window(world, qtbot):
    window = _open(world, qtbot)

    review_window.close_for(world.owner)

    assert world.owner.shared_review_window is None and not window.isVisible()


# ------------------------------------------------------------------ Share and Join

def _share(window, repo, target, login="boss"):
    dialog = share_dialog.ShareDialog(window, window.project_manager.project, window.project_dir)
    dialog.login.setText(login)
    dialog.repo.setText(str(repo))
    dialog.patch_1.setText("github.com/x/patch-gc")
    dialog.members.add_row("olena", "translator")
    return dialog


def test_share_creates_the_repo_at_revision_one_and_a_package(qtbot, tmp_path, said, monkeypatch):
    window = Window(tmp_path / "owner")
    qtbot.addWidget(window)
    window.edit(NAMES[0], 0, "Привіт")
    repo, target = tmp_path / "repo", tmp_path / "pkg.zip"
    dialog = _share(window, repo, target)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(share_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))

    dialog.create()

    assert store.read_collab(repo)["revision"] == 1 and store.read_collab(repo)["repos"]["patch_gc"] == "github.com/x/patch-gc"
    assert [(m.login, m.role) for m in store.read_members(repo)] == [("boss", "owner"), ("olena", "translator")]
    assert store.read_main(repo)["Shared/message.msbt"]["0000"][0][1] == "Привіт"
    assert "published revision 1" in said[-1] and target.is_file()
    with zipfile.ZipFile(target) as z:
        assert "manifest.json" in z.namelist() and "Secret original" not in z.read("base.json").decode("utf-8")
    assert store.read_config(window.project_dir) == {"repo": str(repo), "login": "boss"}
    for file in repo.rglob("*.json"):
        assert "Secret original" not in file.read_text(encoding="utf-8")

    dialog.create()                                      # again: nothing changed, so nothing is published
    assert "nothing was published" in said[-1] and store.read_collab(repo)["revision"] == 1
    assert "The repo folder was empty: published revision 1." not in said[-1]


def test_join_imports_the_package_and_opens_the_project(qtbot, tmp_path, said, monkeypatch):
    owner = Window(tmp_path / "owner")
    qtbot.addWidget(owner)
    repo, target = tmp_path / "repo", tmp_path / "pkg.zip"
    dialog = _share(owner, repo, target)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(share_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    dialog.create()
    member = Window(tmp_path / "member_home")
    qtbot.addWidget(member)

    join = join_dialog.JoinDialog(member)
    qtbot.addWidget(join)
    join.login.setText("olena")
    join.package.setText(str(target))
    join.repo.setText(str(repo))
    join.target.setText(str(tmp_path / "joined"))
    join.join()

    assert store.read_config(tmp_path / "joined") == {"repo": str(repo), "login": "olena"}
    assert member.opened == [str(tmp_path / "joined" / "project.uiproj")]
    assert (tmp_path / "joined" / "project.uiproj").is_file()


def test_a_bad_login_gets_the_cores_message(qtbot, tmp_path, said):
    member = Window(tmp_path / "m")
    qtbot.addWidget(member)
    join = join_dialog.JoinDialog(member)
    qtbot.addWidget(join)
    join.login.setText("о лена")

    join.join()

    assert said[-1].startswith("A login may use only")


def test_the_menu_enables_what_the_project_allows(qtbot, tmp_path, said):
    from PyQt6.QtWidgets import QMenu
    window = Window(tmp_path / "w")
    qtbot.addWidget(window)
    tools = QMenu(window)

    menu.install_menu(window, tools)
    enabled = lambda: {name: a.isEnabled() for name, a in window.shared_actions.items()}  # noqa: E731
    assert enabled() == {"share": True, "join": True, "get": False, "send": False, "review": False}
    assert [a.text() for a in window.shared_menu.actions() if a.text()] == [
        "Share Project…", "Join a Translation…", "Get Changes", "Send My Changes", "To Review…",
        "Send Changes on Save", "Get Changes Automatically (every 5 minutes)"]
    assert all(a.isChecked() for a in window.shared_switches.values())

    store.write_config(window.project_dir, str(tmp_path / "repo"), "boss")
    menu.refresh(window)
    assert all(enabled().values())
    window.project_manager = None
    menu.refresh(window)
    assert enabled() == {"share": False, "join": True, "get": False, "send": False, "review": False}


# ------------------------------------------------------------------ real threads

def test_a_repo_call_runs_off_the_gui_thread_and_ends_cleanly(qtbot, tmp_path, said, monkeypatch):
    monkeypatch.setattr(app_mode, "headless", False)
    window = QWidget()
    qtbot.addWidget(window)
    seen = {}

    def work(cancelled):
        seen["thread"] = QThread.currentThread()
        return "done"

    session.run_repo_call(window, work, lambda value: seen.update(value=value, back=QThread.currentThread()), "x")
    qtbot.waitUntil(lambda: "value" in seen, timeout=5000)

    assert seen["value"] == "done" and seen["thread"] != QThread.currentThread() and seen["back"] == QThread.currentThread()
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)


def test_a_refusal_in_a_thread_reaches_the_user_as_its_message(qtbot, said, monkeypatch):
    monkeypatch.setattr(app_mode, "headless", False)
    window = QWidget()
    qtbot.addWidget(window)

    def work(_cancelled):
        raise session.RepoError("no way")
    session.run_repo_call(window, work, lambda _v: None, "x")

    qtbot.waitUntil(lambda: said == ["no way"], timeout=5000)
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)


def test_the_review_window_loads_in_a_thread_and_closing_it_stops_the_worker(world, qtbot, monkeypatch):
    _proposals(world)
    monkeypatch.setattr(app_mode, "headless", False)
    window = _open(world, qtbot)

    qtbot.waitUntil(lambda: window.model.rowCount() == 2, timeout=5000)
    window.close()

    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)
    assert world.owner.shared_review_window is None


# ------------------------------------------------------------------ review fixes

def _dialog(qtbot, window, repo, monkeypatch, target):
    dialog = _share(window, repo, target)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(share_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    return dialog


def test_share_decides_by_fingerprint_not_by_a_project_id_that_changes_at_every_load(qtbot, tmp_path, said, monkeypatch):
    a, b = Window(tmp_path / "a"), Window(tmp_path / "b")            # the same game text; a project file without an id
    qtbot.addWidget(a)
    qtbot.addWidget(b)
    repo = tmp_path / "repo"
    _dialog(qtbot, a, repo, monkeypatch, tmp_path / "a.zip").create()
    b.project_manager.project.id = "another-id-after-a-reload"

    again = _dialog(qtbot, b, repo, monkeypatch, tmp_path / "b.zip")
    again.members.removeRow(again.members.rowCount() - 1)
    again.create()

    assert "is ready" in said[-1] and (tmp_path / "b.zip").is_file()


def test_share_refuses_a_repo_folder_with_other_game_text(qtbot, tmp_path, said, monkeypatch):
    a = Window(tmp_path / "a")
    qtbot.addWidget(a)
    repo = tmp_path / "repo"
    _dialog(qtbot, a, repo, monkeypatch, tmp_path / "a.zip").create()
    collab = json.loads((repo / "collab.json").read_text(encoding="utf-8"))
    collab["source_fingerprint"] = "0" * 64
    (repo / "collab.json").write_text(json.dumps(collab), encoding="utf-8")

    again = _dialog(qtbot, a, repo, monkeypatch, tmp_path / "again.zip")
    again.members.removeRow(again.members.rowCount() - 1)         # the members came from the repo folder already
    again.create()

    assert "another project" in said[-1] and not (tmp_path / "again.zip").exists()


def test_get_writes_the_base_only_after_a_successful_save(world):
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)
    world.member.saver.ok = False

    sync.get_changes(world.member)

    assert world.member.saver.calls == 1 and store.read_base(world.member.project_dir).revision == 1
    bar = world.member.statusBar().currentMessage()
    assert "could not be saved" in bar and "base.json" in bar
    world.member.saver.ok = True
    sync.get_changes(world.member)                     # the texts are in memory: nothing new to take, base moves
    assert store.read_base(world.member.project_dir).revision == 2 and world.member.saver.base_at_save[-1] == 1


def test_publish_and_create_package_save_the_project_first_and_stop_when_it_fails(world, qtbot, monkeypatch):
    window = _open(world, qtbot)
    world.owner.saver.ok = False

    window.publish_button.click()
    assert store.read_collab(world.repo)["revision"] == 1 and "could not be saved" in world.owner.statusBar().currentMessage()

    fresh = Window(world.tmp / "fresh")
    qtbot.addWidget(fresh)
    fresh.saver.ok = False
    _dialog(qtbot, fresh, world.tmp / "newrepo", monkeypatch, world.tmp / "n.zip").create()
    assert not (world.tmp / "newrepo").exists() and not (world.tmp / "n.zip").exists()
    assert fresh.saver.calls == 1

    world.owner.saver.ok = True
    world.owner.edit(NAMES[0], 0, "Привіт")                  # something to publish
    window.publish_button.click()
    assert store.read_collab(world.repo)["revision"] == 2 and world.owner.saver.calls == 2


def test_a_row_that_changed_after_the_snapshot_is_left_alone_by_get(world):
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)
    world.member.data_processor.drift[(0, 0)] = "typed meanwhile"

    sync.get_changes(world.member)

    assert world.member.data_processor.calls == []
    assert "1 rows were changed in your project while Get ran" in world.said[-1] and "reload" not in world.said[-1]
    base = store.read_base(world.member.project_dir)
    assert base.revision == 2 and base.value(("Shared/message.msbt", "0000", 0)) is None   # the old base value


def test_accept_leaves_a_row_that_changed_and_reloads(world, qtbot):
    _proposals(world)
    window = _open(world, qtbot)
    world.owner.data_processor.drift[(0, 0)] = "typed meanwhile"

    _select(window, 0)
    window.accept_button.click()

    assert world.owner.data_processor.calls == []
    assert "1 rows changed meanwhile" in world.said[-1] and window.model.rowCount() == 2


def test_two_proposals_for_one_row_are_not_both_applied(world, qtbot):
    world.member.edit(NAMES[0], 0, "Перше")
    sync.send_changes(world.member)
    other = make(qtbot, world.tmp, "olena2", world.repo, "taras")           # a moderator proposes the same row
    other.edit(NAMES[0], 0, "Друге")
    store.write_base(other.project_dir, store.Base(1, store.main_values(store.read_main(world.repo))))
    sync.send_changes(other)
    window = _open(world, qtbot)
    assert window.model.rowCount() == 2

    window.table.selectAll()
    window.accept_button.click()

    assert [c[2] for c in world.owner.data_processor.calls] == ["Перше"]
    assert "1 rows changed meanwhile" in world.said[-1]


def test_apply_rows_with_the_real_data_state_processor(tmp_path):
    from core.data_state_processor import DataStateProcessor
    from test_core.test_translation_memory import _window as real_window
    mw = real_window(tmp_path, [["Hello", "Bye"]])
    mw.data_processor = DataStateProcessor(mw)

    skipped = sync.apply_rows(mw, [(0, 0, "Привіт", "Hello"), (0, 1, "Нове", "not what is there")])

    assert skipped == [(0, 1, "Нове", "not what is there")]
    assert mw.data_processor.get_current_string_text(0, 0)[0] == "Привіт"
    assert mw.data_processor.get_current_string_text(0, 1)[0] == "Bye"
    assert mw.undo_manager.record_action.call_args.args[0] == "SHARED_TRANSLATION"


def test_a_demoted_owner_is_refused_by_the_core(world, qtbot):
    window = _open(world, qtbot)
    store.write_members(world.repo, [store.Member("boss", "translator"), store.Member("olena", "owner")])

    window.publish_button.click()

    assert world.said[-1] == "Only the owner can publish." and store.read_collab(world.repo)["revision"] == 1


def test_a_reload_while_busy_waits_and_runs_when_the_operation_ends(world, qtbot, monkeypatch):
    window = _open(world, qtbot)
    loads = []
    real = review_window.load_review
    monkeypatch.setattr(review_window, "load_review", lambda *a, **k: loads.append(1) or real(*a, **k))
    window._busy = True

    window.reload()
    review_window.open_review(world.owner)            # an open window is raised, not reloaded under a running job
    assert window._reload_wanted and loads == []

    window._busy = False
    window._start(lambda _cancelled: "x", lambda _v: None, "x")      # any operation ends: the wanted reload runs

    assert loads == [1] and not window._reload_wanted


def test_the_write_guard_stops_a_cancel_before_the_first_write_only():
    guard = session.WriteGuard()
    with pytest.raises(Cancelled):
        guard.begin_write(lambda: True)
    assert not guard.writing
    guard.begin_write(lambda: False)
    assert guard.writing


def test_the_write_guard_decides_a_race_one_way_only():
    cancel_first = session.WriteGuard()
    assert cancel_first.request_cancel() is True            # the user won: the worker must not write
    with pytest.raises(Cancelled):
        cancel_first.begin_write(lambda: False)
    assert not cancel_first.writing
    write_first = session.WriteGuard()
    write_first.begin_write(lambda: False)
    assert write_first.request_cancel() is False            # the worker won: the cancel is refused
    write_first.begin_write(lambda: True)                   # a second call in the same operation is no new start
    assert write_first.writing


def test_a_cancel_after_the_first_write_still_reports_the_result(qtbot, said, monkeypatch):
    from PyQt6.QtWidgets import QProgressDialog, QPushButton
    monkeypatch.setattr(app_mode, "headless", False)
    window = QWidget()
    qtbot.addWidget(window)
    guard, started, release, results = session.WriteGuard(), threading.Event(), threading.Event(), []

    def work(cancelled):
        guard.begin_write(cancelled)
        started.set()
        release.wait(10)
        return "written"
    session.run_repo_call(window, work, results.append, "x", guard)
    try:
        assert started.wait(5)
        progress = window.findChild(QProgressDialog)
        progress.findChild(QPushButton).click()        # Cancel
        assert progress.isVisible() and progress.labelText() == "Finishing…"      # the window stays until the result
        assert progress.findChild(QPushButton) is None
    finally:
        release.set()

    qtbot.waitUntil(lambda: results == ["written"], timeout=5000)
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)


def test_the_get_message_lists_the_rejected_rows_with_their_reasons(world):
    world.member.edit(NAMES[0], 0, "Погано")
    key = ("Shared/message.msbt", "0000", 0)
    rejected = store.Decisions(rejected={"olena": [store.Rejection(key, text_hash("Погано", "Hello"), "too rude")]})
    core_publish(world.owner, world.repo, decisions=rejected)

    sync.get_changes(world.member)

    assert "1 rejected" in world.said[-1] and world.said.details[-1] == "message · 1 — too rude"


def test_the_rejected_list_is_capped():
    rows = [store.Rejection(("f", "b", i), "0" * 16, "r") for i in range(25)]

    lines = sync.rejected_details(SimpleNamespace(rejected=rows), BlockNames()).split("\n")

    assert len(lines) == 21 and lines[0] == "b · 1 — r" and lines[-1] == "and 5 more"


def test_the_members_table_keeps_the_ids(qtbot):
    table = share_dialog.MembersTable()
    qtbot.addWidget(table)
    table.set_members([store.Member("boss", "owner", "100"), store.Member("olena", "translator", 42)])
    table.add_row("new")

    assert [(m.login, m.role, m.id) for m in table.members()] == [
        ("boss", "owner", "100"), ("olena", "translator", 42), ("new", "translator", None)]


def test_the_late_link_reply_keeps_what_the_user_typed(qtbot, tmp_path, said):
    window = Window(tmp_path / "w")
    qtbot.addWidget(window)
    dialog = share_dialog.ShareDialog(window, window.project_manager.project, window.project_dir)
    qtbot.addWidget(dialog)
    dialog.translation_repo.setText("typed")
    dialog.members.add_row("mine", "observer")
    dialog.login.textEdited.emit("zed")
    collab = {"repos": {"translation": "old", "patch_gc": "p1", "patch_hd": ""}}

    dialog._linked(True, (session.Context(window.project_dir, tmp_path / "r", "other"), collab, MEMBERS))

    assert dialog.translation_repo.text() == "typed" and dialog.patch_1.text() == "p1"
    assert dialog.members.rowCount() == 2 and dialog.login.text() == "boss"


def test_a_project_name_with_markup_is_shown_as_text(qtbot, tmp_path, said):
    window = Window(tmp_path / "w")
    window.project_manager.project.name = "<b>x</b> & y"
    qtbot.addWidget(window)
    dialog = share_dialog.ShareDialog(window, window.project_manager.project, window.project_dir)
    qtbot.addWidget(dialog)

    from PyQt6.QtWidgets import QLabel
    assert any(l.text() == "<b>x</b> & y" and l.textFormat() == Qt.TextFormat.PlainText for l in dialog.findChildren(QLabel))


def test_the_review_table_shares_the_width_between_the_texts(world, qtbot):
    from PyQt6.QtWidgets import QHeaderView
    _proposals(world)
    window = _open(world, qtbot)
    header = window.table.horizontalHeader()

    modes = [header.sectionResizeMode(c) for c in range(window.model.columnCount())]

    assert modes[3:] == [QHeaderView.ResizeMode.Stretch] * 4 and "…" not in window.model.data(window.model.index(0, 4))


def test_declining_the_publish_confirmation_writes_nothing(world, qtbot, monkeypatch):
    _proposals(world)
    window = _open(world, qtbot)
    asked = []
    monkeypatch.setattr(session, "confirm", lambda parent, text: asked.append(text) or False)

    window.publish_button.click()

    assert len(asked) == 1 and "Nothing is published until you press this button" in asked[0]
    assert store.read_collab(world.repo)["revision"] == 1 and world.owner.saver.calls == 0


# ------------------------------------------------------------------ real threads

def test_get_send_and_publish_run_off_the_gui_thread(world, qtbot, monkeypatch):
    monkeypatch.setattr(app_mode, "headless", False)
    monkeypatch.setattr(session, "confirm", lambda parent, text: True)
    threads = {}

    def spy(name):
        real = getattr(merge, name)

        def wrapped(*args, **kwargs):
            threads[name] = QThread.currentThread()
            return real(*args, **kwargs)
        monkeypatch.setattr(merge, name, wrapped)
    for name in ("plan_get", "build_inbox", "write_publish"):
        spy(name)
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)
    gui = QThread.currentThread()

    sync.get_changes(world.member)
    qtbot.waitUntil(lambda: any("texts taken" in m for m in world.said), timeout=8000)
    world.member.edit(NAMES[0], 1, "Нове")
    sync.send_changes(world.member)
    qtbot.waitUntil(lambda: any("Sent 1 changes" in m for m in world.said), timeout=8000)
    review_window.open_review(world.owner)
    window = world.owner.shared_review_window
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: window.model.rowCount() == 1, timeout=8000)
    window.table.selectRow(0)
    window.accept_button.click()
    window.publish_button.click()
    qtbot.waitUntil(lambda: any("Published revision 3" in m for m in world.said), timeout=8000)

    assert all(thread != gui for thread in threads.values()) and set(threads) == {"plan_get", "build_inbox", "write_publish"}
    assert store.read_main(world.repo)["Shared/message.msbt"]["0000"][1][1] == "Нове"
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=8000)


def test_closing_the_window_stops_a_running_load(world, qtbot, monkeypatch):
    monkeypatch.setattr(app_mode, "headless", False)
    started, gate, seen = threading.Event(), threading.Event(), {}

    def slow_load(project_dir, snapshot, names, cancelled):
        started.set()
        while not cancelled() and not gate.wait(0.01):
            pass
        seen["cancelled"] = cancelled()
        raise Cancelled("stopped")
    monkeypatch.setattr(review_window, "load_review", slow_load)
    review_window.open_review(world.owner)
    window = world.owner.shared_review_window
    qtbot.addWidget(window)
    try:
        assert started.wait(5)
        window.close()
        qtbot.waitUntil(lambda: "cancelled" in seen, timeout=5000)
    finally:
        gate.set()

    assert seen["cancelled"] is True and world.owner.shared_review_window is None
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)


# ------------------------------------------------------------------ polish

def test_get_counts_are_disjoint_and_conflicts_are_named_by_block(world, monkeypatch):
    world.owner.edit(NAMES[0], 0, "Їх0")
    world.owner.edit(NAMES[0], 2, "Їх2")
    core_publish(world.owner, world.repo)
    world.member.edit(NAMES[0], 0, "Моє0")
    world.member.edit(NAMES[0], 2, "Моє2")
    seen = {}

    class Dialog:
        def __init__(self, conflicts, parent, **labels):
            self.conflicts = conflicts
            seen["rows"] = labels["row_labels"]

        def exec(self):
            return QDialog.DialogCode.Accepted

        def phone_keys(self):
            return {c.key for c in self.conflicts}
    monkeypatch.setattr(sync, "StringConflictDialog", Dialog)

    sync.get_changes(world.member)

    assert "0 texts taken, 0 conflicts kept as yours, 2 replaced" in world.said[-1]
    assert sorted(seen["rows"].values()) == ["message · 1", "message · 3"]


def test_send_with_nothing_to_send_says_so(world):
    sync.send_changes(world.member)

    assert world.said[-1] == "You have no changes to send."
    assert (world.repo / "inbox" / "olena.json").is_file()


# ------------------------------------------------------------------ final fix round

def test_edit_of_a_row_that_changed_records_no_decision(world, qtbot, monkeypatch):
    _proposals(world)
    window = _open(world, qtbot)
    monkeypatch.setattr(review_window.QInputDialog, "getMultiLineText", lambda *a, **k: ("Здоров", True))
    world.owner.data_processor.drift[(0, 0)] = "typed meanwhile"

    _select(window, 0)
    window.edit_button.click()

    assert world.owner.data_processor.calls == []
    assert store.read_decisions(world.owner.project_dir).rejected == {}      # no "Accepted with an edit."
    assert window.model.rowCount() == 2


def test_accept_counts_only_the_rows_that_were_applied(world, qtbot, monkeypatch):
    _proposals(world)
    window = _open(world, qtbot)
    status = []
    monkeypatch.setattr(window, "_say", status.append)
    world.owner.data_processor.drift[(0, 0)] = "typed meanwhile"

    window.table.selectAll()
    window.accept_button.click()

    assert [c[:3] for c in world.owner.data_processor.calls] == [(0, 2, "Бувай")]
    assert any(s.startswith("Accepted 1.") for s in status) and not any(s.startswith("Accepted 2.") for s in status)


def test_one_operation_at_a_time(world, qtbot, said):
    window = _open(world, qtbot)
    session.set_busy(world.member, True)

    sync.get_changes(world.member)
    sync.send_changes(world.member)
    share_dialog.share_project(world.member)
    join_dialog.join_translation(world.member)

    assert world.said[-4:] == [world.said[-1]] * 4 and world.said[-1].startswith("Another shared-translation operation")
    assert world.member.data_processor.calls == [] and world.member.saver.calls == 0
    session.set_busy(world.member, False)

    session.set_busy(world.owner, True)                     # the review window's buttons are off while any job runs
    window._set_busy(False)
    assert not window.accept_button.isEnabled() and not window.publish_button.isEnabled()
    session.set_busy(world.owner, False)
    window._set_busy(False)
    assert window.accept_button.isEnabled()


def test_the_busy_flag_is_cleared_after_a_success_a_refusal_and_a_crash(world):
    ok, refusal, crash = [], [], []

    def refuse(_cancelled):
        raise session.RepoError("no")

    def explode(_cancelled):
        raise RuntimeError("boom")
    session.run_repo_call(world.owner, lambda _c: 1, ok.append, "x")
    assert session.busy(world.owner) is False and ok == [1]
    session.run_repo_call(world.owner, refuse, refusal.append, "x")
    assert session.busy(world.owner) is False and refusal == []
    session.run_repo_call(world.owner, explode, crash.append, "x")
    assert session.busy(world.owner) is False and world.said[-1] == "The operation failed; see the log."


def test_the_menu_is_off_while_an_operation_runs(qtbot, tmp_path, said):
    from PyQt6.QtWidgets import QMenu
    window = Window(tmp_path / "w")
    qtbot.addWidget(window)
    store.write_config(window.project_dir, str(tmp_path / "repo"), "boss")
    menu.install_menu(window, QMenu(window))
    session.set_busy(window, True)

    menu.refresh(window)

    assert not any(a.isEnabled() for a in window.shared_actions.values())


def test_a_cancel_that_wins_the_race_writes_nothing_and_frees_the_busy_flag(qtbot, said, monkeypatch):
    from PyQt6.QtWidgets import QProgressDialog, QPushButton
    monkeypatch.setattr(app_mode, "headless", False)
    window = QWidget()
    qtbot.addWidget(window)
    guard, started, release, wrote = session.WriteGuard(), threading.Event(), threading.Event(), []

    def work(cancelled):
        started.set()
        release.wait(10)
        guard.begin_write(cancelled)
        wrote.append(1)
    session.run_repo_call(window, work, lambda _v: None, "x", guard)
    try:
        assert started.wait(5)
        window.findChild(QProgressDialog).findChild(QPushButton).click()
        assert session.busy(window) is False
    finally:
        release.set()
    qtbot.waitUntil(lambda: not thread_utils._running, timeout=5000)

    assert wrote == []


def _create(qtbot, window, repo, monkeypatch, name):
    dialog = _dialog(qtbot, window, repo, monkeypatch, window.project_dir.parent / name)
    dialog.members.removeRow(dialog.members.rowCount() - 1)
    dialog.create()
    return dialog


def test_share_refuses_a_non_empty_folder_that_is_not_a_repo_folder(qtbot, tmp_path, said, monkeypatch):
    window = Window(tmp_path / "a")
    qtbot.addWidget(window)
    repo = tmp_path / "docs"
    repo.mkdir()
    (repo / "mine.txt").write_text("keep", encoding="utf-8")

    _dialog(qtbot, window, repo, monkeypatch, tmp_path / "a.zip").create()

    assert "not empty" in said[-1] and [p.name for p in repo.iterdir()] == ["mine.txt"] and not (tmp_path / "a.zip").exists()


@pytest.mark.parametrize("where", ["inside the project", "holds the project", "inside the source folder"])
def test_share_refuses_a_repo_folder_that_overlaps_the_project(qtbot, tmp_path, said, monkeypatch, where):
    window = Window(tmp_path / "a")
    qtbot.addWidget(window)
    repo = {"inside the project": tmp_path / "a" / "repo", "holds the project": tmp_path,
            "inside the source folder": tmp_path / "a" / "src" / "repo"}[where]

    _dialog(qtbot, window, repo, monkeypatch, tmp_path / "out" / "a.zip").create()

    assert "overlap" in said[-1] and not (tmp_path / "out" / "a.zip").exists()
    assert not (repo / "collab.json").exists() and not (window.project_dir / "collab").exists()


def test_a_project_ahead_of_the_repo_folder_asks_before_publishing(world, qtbot, monkeypatch):
    asked = []
    answer = [False]
    monkeypatch.setattr(session, "confirm", lambda parent, text: asked.append(text) or answer[0])
    world.owner.edit(NAMES[0], 0, "Привіт")                   # not published yet

    _create(qtbot, world.owner, world.repo, monkeypatch, "one.zip")
    assert asked == ["The repo folder is at revision 1. Your project has texts that are not published yet. "
                     "Creating the package publishes revision 2 first."]
    assert store.read_collab(world.repo)["revision"] == 1 and not (world.tmp / "one.zip").exists()

    answer[0] = True
    _create(qtbot, world.owner, world.repo, monkeypatch, "two.zip")
    assert store.read_collab(world.repo)["revision"] == 2 and (world.tmp / "two.zip").is_file()
    assert "Published revision 2." in world.said[-1]
    assert store.read_main(world.repo)["Shared/message.msbt"]["0000"][0][1] == "Привіт"

    asked.clear()
    _create(qtbot, world.owner, world.repo, monkeypatch, "three.zip")       # clean now: no question
    assert asked == [] and "nothing was published" in world.said[-1]


def test_the_first_publish_of_an_empty_folder_asks_nothing(qtbot, tmp_path, said, monkeypatch):
    window = Window(tmp_path / "a")
    qtbot.addWidget(window)
    monkeypatch.setattr(session, "confirm", lambda parent, text: pytest.fail("asked"))

    _dialog(qtbot, window, tmp_path / "repo", monkeypatch, tmp_path / "a.zip").create()

    assert store.read_collab(tmp_path / "repo")["revision"] == 1


def test_get_counts_leave_out_the_rows_that_were_skipped(world):
    world.owner.edit(NAMES[0], 0, "Один")
    world.owner.edit(NAMES[0], 1, "Два")
    core_publish(world.owner, world.repo)
    world.member.data_processor.drift[(0, 0)] = "typed meanwhile"

    sync.get_changes(world.member)

    assert "1 texts taken" in world.said[-1] and "1 rows were changed in your project" in world.said[-1]


def test_get_reads_base_json_once_and_a_failed_save_does_not_open_a_second_dialog(world, qtbot, monkeypatch):
    from PyQt6.QtWidgets import QStatusBar
    world.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(world.owner, world.repo)
    reads = []
    real = store.read_base
    def counting(folder):
        if sys._getframe(1).f_code.co_filename.endswith("sync.py"):        # not the test doubles' own reads
            reads.append(1)
        return real(folder)
    monkeypatch.setattr(store, "read_base", counting)
    bar = QStatusBar()
    qtbot.addWidget(bar)
    world.member.statusBar = lambda: bar
    world.member.saver.ok = False
    before = len(world.said)

    sync.get_changes(world.member)

    assert len(reads) == 1 and len(world.said) == before          # no message box: the save showed its own
    assert "base.json" in bar.currentMessage()


def test_send_saves_the_project_first_and_stops_when_that_fails(world):
    world.member.edit(NAMES[0], 0, "Привіт")
    world.member.saver.ok = False

    sync.send_changes(world.member)

    assert world.member.saver.calls == 1 and not (world.repo / "inbox" / "olena.json").exists()
    assert world.member.statusBar().currentMessage() == "The project could not be saved, so nothing was sent."
    world.member.saver.ok = True
    sync.send_changes(world.member)
    assert world.member.saver.calls == 2 and "Sent 1 changes" in world.said[-1]


def test_the_problems_column_uses_the_scan_without_changing_the_project(world, qtbot):
    calls = []
    problems = {"TAG_WARNING": {"name": "Tag warning"}}

    class Scan:
        def analyze_text(self, block, string, text, original):
            calls.append((block, string, text))
            return [{"TAG_WARNING"}, set()]
    world.owner.issue_scan_handler = Scan()
    world.owner.current_game_rules = SimpleNamespace(get_problem_definitions=lambda: problems)
    world.owner.data_store.problems_per_subline = {}
    world.member.edit(NAMES[0], 0, "Привіт")
    sync.send_changes(world.member)
    window = _open(world, qtbot)
    index = window.model.index(0, review_window.PROBLEMS)

    qtbot.waitUntil(lambda: "Tag warning" in (window.model.data(index) or ""), timeout=3000)

    assert calls == [(0, 0, "Привіт")] and world.owner.data_store.problems_per_subline == {}


def test_problem_names_are_translated_like_the_editor_tooltips(world, qtbot):
    from core import i18n

    class Scan:
        def analyze_text(self, block, string, text, original):
            return [{"SHORT"}]
    world.owner.issue_scan_handler = Scan()
    world.owner.current_game_rules = SimpleNamespace(get_problem_definitions=lambda: {"SHORT": {"name": "Short Subline"}})
    world.member.edit(NAMES[0], 0, "Привіт")
    sync.send_changes(world.member)
    window = _open(world, qtbot)
    qtbot.waitUntil(lambda: window.model.rowCount() == 1, timeout=3000)
    item = window.model.item_at(0)
    before = i18n.current_language()
    try:
        i18n.set_language("uk")
        assert review_window.problems_for(world.owner, item).startswith("Короткий підрядок")
    finally:
        i18n.set_language(before)


# ------------------------------------------------------------------ fonts and textures in the project

class _AssetRules:
    """What the dialogs ask the plugin: two descriptors and one place where the game's files lie."""

    def __init__(self, game):
        self.game = game

    def get_font_sources(self):
        return [{"label": "Dialogue font", "format": "bffnt_wiiu", "path": "Font/a.bffnt"}]

    def get_texture_sources(self):
        return []

    def get_asset_search_roots(self, project_dir):
        return [(str(self.game), None)]


def test_share_lists_the_game_files_copies_them_in_and_the_member_is_told_what_is_missing(
        qtbot, tmp_path, said, monkeypatch):
    game = tmp_path / "game"
    (game / "Font").mkdir(parents=True)
    (game / "Font" / "a.bffnt").write_bytes(b"font")
    owner = Window(tmp_path / "owner")
    qtbot.addWidget(owner)
    owner.current_game_rules = _AssetRules(game)
    repo, target = tmp_path / "repo", tmp_path / "pkg.zip"
    dialog = _share(owner, repo, target)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(share_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    asked = []
    monkeypatch.setattr(session, "confirm", lambda parent, text: asked.append(text) or False)

    assert dialog.assets_table.item(0, 0).text() == "Dialogue font" and dialog.assets_table.item(0, 1).text() == "missing"
    assert dialog.assets_summary.text() == "1 of 1 fonts and textures need attention."
    dialog.create()
    assert "1 fonts or textures" in asked[0] and not target.exists()        # declined: nothing was created

    dialog.copy_assets()

    assert (tmp_path / "owner" / "src" / "Font" / "a.bffnt").read_bytes() == b"font"
    assert "Copied 1 files" in said[-1]
    assert dialog.assets_summary.text() == "✓ All 1 fonts and textures are in the project." and dialog.assets_table.isHidden()
    asked.clear()
    monkeypatch.setattr(session, "confirm", lambda parent, text: True)
    dialog.create()
    with zipfile.ZipFile(target) as z:
        assert "source/Font/a.bffnt" in z.namelist()
    member = Window(tmp_path / "member_home")
    qtbot.addWidget(member)
    join = join_dialog.JoinDialog(member)
    qtbot.addWidget(join)
    join.login.setText("olena")
    join.package.setText(str(target))
    join.repo.setText(str(repo))
    join.target.setText(str(tmp_path / "joined"))
    join.join()
    assert "not in the project" in said[-1]            # the real plugin's fonts are not in this fake project


def test_create_checks_the_files_itself_and_update_replaces_a_stale_copy(qtbot, tmp_path, said, monkeypatch):
    game = tmp_path / "game"
    (game / "Font").mkdir(parents=True)
    (game / "Font" / "a.bffnt").write_bytes(b"font-1")
    owner = Window(tmp_path / "owner")
    qtbot.addWidget(owner)
    owner.current_game_rules = _AssetRules(game)
    target = tmp_path / "pkg.zip"
    dialog = _share(owner, tmp_path / "repo", target)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(share_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    dialog.copy_assets()
    mine = tmp_path / "owner" / "src" / "Font" / "a.bffnt"
    (game / "Font" / "a.bffnt").write_bytes(b"font-2")             # the owner went on editing the game folder
    dialog._entries = []                                           # the list on screen is not ready: Create must not rely on it
    asked = []
    monkeypatch.setattr(session, "confirm", lambda parent, text: asked.append(text) or False)

    dialog.create()

    assert len(asked) == 1 and "1 fonts or textures of the project differ" in asked[0] and not target.exists()
    dialog.update_assets()
    assert "Edits made to the project's copies will be lost" in asked[-1] and mine.read_bytes() == b"font-1"
    monkeypatch.setattr(session, "confirm", lambda parent, text: True)

    dialog.update_assets()

    assert mine.read_bytes() == b"font-2" and "Replaced 1 files" in said[-1]
    assert dialog.assets_summary.text() == "✓ All 1 fonts and textures are in the project." and dialog.assets_table.isHidden()


def test_update_leaves_the_translation_of_a_text_block_alone(qtbot, tmp_path, said, monkeypatch):
    """The font descriptor's file is also a text block of the project: Update must not replace it."""
    game = tmp_path / "game"
    (game / "Font").mkdir(parents=True)
    (game / "Font" / "a.bffnt").write_bytes(b"game-bytes")
    owner = Window(tmp_path / "owner")
    qtbot.addWidget(owner)
    owner.current_game_rules = _AssetRules(game)
    owner.project_manager.project.blocks.append(
        SimpleNamespace(source_file="Font/a.bffnt", translation_file="Font/a.bffnt", name="Font text"))
    mine = tmp_path / "owner" / "src" / "Font" / "a.bffnt"
    mine.parent.mkdir(parents=True)
    mine.write_bytes(b"owner-text")
    dialog = _share(owner, tmp_path / "repo", tmp_path / "pkg.zip")
    qtbot.addWidget(dialog)
    monkeypatch.setattr(session, "confirm", lambda parent, text: True)

    dialog.update_assets()

    assert mine.read_bytes() == b"owner-text" and "same as in the game folders" in said[-1]
    assert dialog.assets_summary.text() == "✓ All 1 fonts and textures are in the project." and dialog.assets_table.isHidden()


def test_the_update_message_names_replaced_failed_and_stopped(qtbot, tmp_path, said):
    owner = Window(tmp_path / "owner")
    qtbot.addWidget(owner)
    dialog = _share(owner, tmp_path / "repo", tmp_path / "pkg.zip")
    qtbot.addWidget(dialog)

    dialog._updated(share_dialog.project_assets.Report(copied=["a.bin"], failed=["C:/p/b.bin"], stopped=True))

    assert said[-1] == ("Replaced 1 files of the project with the game folder files. "
                        "1 files could not be replaced. Stopped before the end.")
    assert said.details[-1] == "C:/p/b.bin"


def test_only_the_changed_settings_are_written_and_a_bad_file_is_a_refusal(tmp_path):
    path = tmp_path / "project_settings.json"
    path.write_text(json.dumps({"lines_per_page": 5, "fonts_dir_path": "old"}), encoding="utf-8")

    session.write_project_settings(tmp_path, {"fonts_dir_path": "new"})

    assert json.loads(path.read_text(encoding="utf-8")) == {"lines_per_page": 5, "fonts_dir_path": "new"}
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(session.RepoError):
        session.write_project_settings(tmp_path, {"fonts_dir_path": "x"})
    assert path.read_text(encoding="utf-8") == "{broken"


# ------------------------------------------------------------------ accepted with an edit

def test_an_edited_rejection_is_written_only_when_set_and_old_files_read_as_not_edited(tmp_path):
    key = ("f", "b", 3)
    store.write_reviews(tmp_path, {"olena": [store.Rejection(key, "a" * 16, "no"),
                                             store.Rejection(("f", "b", 4), "b" * 16, "", True)]})
    raw = json.loads((tmp_path / "reviews" / "olena.json").read_text(encoding="utf-8"))["rejected"]
    assert "edited" not in raw[0] and raw[1]["edited"] is True
    read = store.read_reviews(tmp_path)["olena"]
    assert [r.edited for r in read] == [False, True]


def test_an_owner_edit_reaches_the_member_as_accepted_with_an_edit_not_a_conflict(world, monkeypatch):
    world.member.edit(NAMES[0], 0, "Моє")
    sync.send_changes(world.member)
    sent = json.loads((world.repo / "inbox" / "olena.json").read_text(encoding="utf-8"))["changes"][0]
    key = (sent["file"], sent["block"], sent["row"])
    decisions = store.Decisions()
    store.add_rejections(decisions.rejected, "olena", [store.Rejection(key, text_hash("Моє", "Hello"), "", True)])
    world.owner.edit(NAMES[0], 0, "Моє!")
    core_publish(world.owner, world.repo, decisions=decisions)
    monkeypatch.setattr(sync, "StringConflictDialog", lambda *a, **k: pytest.fail("a conflict window opened"))

    sync.get_changes(world.member)

    assert world.member.data_processor.calls == [(0, 0, "Моє!", "SHARED_TRANSLATION")]
    assert "1 accepted with an edit" in world.said[-1] and "0 rejected" in world.said[-1]
    assert "1 texts taken" not in world.said[-1] and "0 texts taken" in world.said[-1]


# ------------------------------------------------------------------ automatic send, get and the toolbar

@pytest.fixture
def automatic(world, monkeypatch):
    """Both windows with the menu and toolbar installed; the send delay is short so a test does not wait."""
    from PyQt6.QtWidgets import QMenu
    monkeypatch.setattr(auto, "SEND_DELAY_MS", 5)
    for window in (world.owner, world.member):
        menu.install_menu(window, QMenu(window))
    return world


def _inbox(world, login="olena"):
    path = world.repo / "inbox" / f"{login}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def test_a_save_sends_the_members_changes_quietly(automatic, qtbot):
    member = automatic.member
    member.edit(NAMES[0], 0, "Привіт")

    member.saver.save_data_action(False, lambda ok: None)

    qtbot.waitUntil(lambda: _inbox(automatic) is not None, timeout=3000)
    assert [c["text"] for c in _inbox(automatic)["changes"]] == ["Привіт"]
    assert automatic.said == []                                        # no message box
    assert member.statusBar().currentMessage() == "Sent 1 changes."
    assert "Sent " in member.shared_auto.label.text()


def test_a_blocked_send_tries_again_and_a_switch_turns_it_off(automatic, qtbot, monkeypatch, app_settings):
    member = automatic.member
    member.edit(NAMES[0], 0, "Привіт")
    asked = []
    real = member.shared_auto.blocked
    monkeypatch.setattr(member.shared_auto, "blocked", lambda: asked.append(1) or len(asked) < 3 or real())

    member.saver.save_data_action(False, lambda ok: None)

    qtbot.waitUntil(lambda: _inbox(automatic) is not None, timeout=3000)
    assert len(asked) >= 3
    member.shared_switches["shared_auto_send"].setChecked(False)
    assert app_settings["shared_auto_send"] is False
    member.edit(NAMES[0], 1, "Ще")
    member.saver.save_data_action(False, lambda ok: None)
    assert not member.shared_auto._send_timer.isActive()


@pytest.mark.parametrize("who, login", [("owner", "boss"), ("watcher", "watcher")])
def test_an_owner_and_an_observer_never_send_on_save(automatic, qtbot, tmp_path, who, login):
    window = automatic.owner if who == "owner" else make(qtbot, tmp_path, who, automatic.repo, login)
    if who != "owner":
        from PyQt6.QtWidgets import QMenu
        menu.install_menu(window, QMenu(window))
    window.edit(NAMES[0], 1, "Нічого")

    window.shared_auto._send_due()                                    # as if the timer fired

    assert _inbox(automatic, login) is None and window.shared_auto.role is not None
    window.saver.save_data_action(False, lambda ok: None)
    assert not window.shared_auto._send_timer.isActive()


def test_a_send_that_meets_a_get_between_its_save_and_its_base_waits(automatic, monkeypatch):
    """Get saves, then writes base.json. A send in between would send the taken text as the member's own."""
    automatic.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(automatic.owner, automatic.repo)
    member, seen = automatic.member, []
    real_save = member.saver.save_data_action

    def save(ask_confirmation=True, on_finished_callback=None):
        def finished(ok):
            member.shared_auto._send_due()                           # the timer fires right after the save
            seen.append(_inbox(automatic))
            on_finished_callback(ok)
        return real_save(ask_confirmation, finished)
    member.saver.save_data_action = save

    sync.get_changes(member)

    assert seen == [None]                                            # blocked: the Get still holds the busy flag
    assert store.read_base(member.project_dir).revision == 2
    member.shared_auto._send_due()
    assert _inbox(automatic)["changes"] == []                        # the taken text is not the member's change


def test_the_quiet_get_takes_new_texts_without_a_message_box(automatic, monkeypatch):
    automatic.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(automatic.owner, automatic.repo)
    member = automatic.member

    member.shared_auto._poll()

    assert member.data_processor.calls == [(0, 0, "Привіт", "SHARED_TRANSLATION")]
    assert store.read_base(member.project_dir).revision == 2 and automatic.said == []
    assert "1 texts taken" in member.statusBar().currentMessage()
    assert "Got revision 2" in member.shared_auto.label.text()
    member.statusBar().clearMessage()
    member.shared_auto._poll()                                       # nothing new: nothing visible
    assert member.statusBar().currentMessage() == "" and len(member.data_processor.calls) == 1


def test_the_quiet_get_skips_unsaved_changes_and_blocked_moments(automatic, monkeypatch):
    automatic.owner.edit(NAMES[0], 0, "Привіт")
    core_publish(automatic.owner, automatic.repo)
    member = automatic.member
    member.data_store.unsaved_changes = True

    member.shared_auto._poll()

    assert member.data_processor.calls == [] and store.read_base(member.project_dir).revision == 1
    member.data_store.unsaved_changes = False
    monkeypatch.setattr(member.shared_auto, "blocked", lambda: True)           # a dialog is open, a project loads
    member.shared_auto._poll()
    assert member.data_processor.calls == [] and store.read_base(member.project_dir).revision == 1
    assert member.shared_auto._open_timer.isActive()        # a blocked check tries again soon, not in five minutes


def test_the_quiet_get_never_opens_the_conflict_window_it_marks_the_button(automatic, monkeypatch):
    automatic.owner.edit(NAMES[0], 0, "Їх")
    core_publish(automatic.owner, automatic.repo)
    member = automatic.member
    member.edit(NAMES[0], 0, "Моє")
    monkeypatch.setattr(sync, "StringConflictDialog", lambda *a, **k: pytest.fail("a conflict window opened"))

    member.shared_auto._poll()

    assert member.data_processor.calls == [] and store.read_base(member.project_dir).revision == 1
    assert member.shared_auto.buttons["get"].text() == "Get (conflicts)"
    assert "Press Get" in member.statusBar().currentMessage()


def test_the_owner_sees_the_number_of_proposals_and_the_toolbar_follows_the_project(automatic, qtbot):
    owner, member = automatic.owner, automatic.member
    member.edit(NAMES[0], 0, "Привіт")
    member.edit(NAMES[0], 1, "Ой")
    sync.send_changes(member)
    assert not owner.shared_auto.toolbar.isHidden()
    assert owner.shared_auto.buttons["review"].isVisible() is False      # the role is not known before the first check

    owner.shared_auto._poll()

    assert owner.shared_auto.pending == 2
    assert owner.shared_auto.buttons["review"].text() == "To Review (2)" and owner.shared_auto.buttons["review"].isVisible()
    assert not member.shared_auto.buttons["review"].isVisible()
    assert not owner.shared_auto.buttons["send"].isVisible()          # the owner has nothing to send
    owner.project_manager = None
    menu.refresh(owner)
    assert owner.shared_auto.toolbar.isHidden() and not owner.shared_auto._get_timer.isActive()


def test_status_text_goes_to_the_main_windows_status_bar_attribute(qtbot, monkeypatch):
    """The real main window keeps the bar itself in ``statusBar`` (not the QMainWindow method): no message box."""
    from PyQt6.QtWidgets import QMainWindow, QStatusBar
    window = QMainWindow()
    qtbot.addWidget(window)
    window.statusBar = QStatusBar()
    boxes = []
    monkeypatch.setattr(session, "notify", lambda *a, **k: boxes.append(a))
    sync.tell_failure(window, "Sent 3 changes.")
    assert window.statusBar.currentMessage() == "Sent 3 changes." and boxes == []
