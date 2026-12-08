"""Shared translation, Qt layer: Get, Send, the review window, Share, Join and the worker lifecycle."""
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QDialog, QWidget

from components.collab_repo import join_dialog, menu, review_window, session, share_dialog, sync
from core.collab.repo import merge, store
from core.collab.repo.rows import build_index, take_snapshot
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
        self.block_names = {str(i): name for i, (_f, name) in enumerate(NAMES)}
        self.physical_block_idx = -1


class _Processor:
    """Records every write and the revision ``base.json`` had at that moment."""

    def __init__(self, window):
        self.window, self.calls, self.base_at_apply = window, [], []

    def update_edited_data(self, block, string, text, action_type="TEXT_EDIT", skip_ui_refresh=False):
        self.calls.append((block, string, text, action_type))
        self.base_at_apply.append(store.read_base(self.window.project_dir).revision)
        self.window.data_store.edited_data[(block, string)] = text


class _Navigation:
    def __init__(self):
        self.calls = []

    def navigate_to_physical_string(self, block, string):
        self.calls.append((block, string))
        return True


class Window(QWidget):
    """The parts of the main window the shared-translation code reads."""

    def __init__(self, folder: Path):
        super().__init__()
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
        self.opened = []
        self.project_action_handler = SimpleNamespace(_open_recent_project=self.opened.append)
        self.refreshed = []
        self.ui_updater = SimpleNamespace(
            update_block_item_text_with_problem_count=self.refreshed.append, update_text_views=lambda: None)

    def edit(self, where, row, text):
        self.data_store.edited_data[(NAMES.index(where), row)] = text


@pytest.fixture
def said(monkeypatch):
    messages = []
    monkeypatch.setattr(session, "notify", lambda mw, text, warning=False: messages.append(text))
    monkeypatch.setattr(session, "remember_login", lambda login: None)
    monkeypatch.setattr(session, "profile_login", lambda: "boss")
    return messages


def make(qtbot, tmp_path, who, repo, login) -> Window:
    window = Window(tmp_path / who)
    qtbot.addWidget(window)
    store.write_config(window.project_dir, str(repo), login)
    return window


def core_publish(window, repo, members=MEMBERS):
    snapshot, names = take_snapshot(window)
    old = store.read_collab(repo) if (repo / "collab.json").exists() else None
    plan = merge.plan_publish(snapshot, build_index(names, snapshot.data), "owner", members, META, old,
                              store.read_reviews(repo), store.Decisions())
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
    assert [(c["block"], c["row"], c["text"]) for c in inbox["changes"]] == [("message", 0, "Привіт")]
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
    assert rows == [("message · 1", "olena"), ("message · 3", "olena · conflict")]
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
    assert [(r.key, r.reason) for r in decisions.rejected["olena"]] == [(("Shared/message.msbt", "message", 0), "too rude")]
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
    assert store.read_main(world.repo)["Shared/message.msbt"]["message"][0][1] == "Привіт"
    assert "Published revision 2" in world.said[-1]


def test_the_problems_column_is_filled_in_slices_for_shown_rows(world, qtbot):
    world.member.edit(NAMES[0], 0, "[Red] Привіт")
    sync.send_changes(world.member)
    window = _open(world, qtbot)
    index = window.model.index(0, 5)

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
    assert store.read_main(repo)["Shared/message.msbt"]["message"][0][1] == "Привіт"
    assert "published revision 1" in said[-1] and target.is_file()
    with zipfile.ZipFile(target) as z:
        assert "manifest.json" in z.namelist() and "Secret original" not in z.read("base.json").decode("utf-8")
    assert store.read_config(window.project_dir) == {"repo": str(repo), "login": "boss"}
    for file in repo.rglob("*.json"):
        assert "Secret original" not in file.read_text(encoding="utf-8")

    dialog.create()                                      # again: nothing changed, so nothing is published
    assert "nothing was published" in said[-1] and store.read_collab(repo)["revision"] == 1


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
    assert [a.text() for a in window.shared_menu.actions()] == [
        "Share Project…", "Join a Translation…", "Get Changes", "Send My Changes", "To Review…"]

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
