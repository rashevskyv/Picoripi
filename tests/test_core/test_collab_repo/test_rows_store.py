"""Keys, hashes, the null rule, logins, the file formats and the trust boundary of the inbox."""
import json
from types import SimpleNamespace

import pytest

from core.collab.repo import store
from core.collab.repo.rows import (RepoError, block_names_of, build_index, duplicate_blocks, sanitize_login, src_hash,
                                   text_value, value_at)
from core.project_models import Block, Project
from .helpers import MEMBERS, MESSAGE, ROM, Person, publish


def _window(directory_mode, files, data, block_names=None):
    """The parts of a main window that ``block_names_of`` reads, around a real project: ``files`` is a list of
    ``(source file, block name)``, one project block each."""
    project = Project(metadata={"is_directory_mode": directory_mode},
                      blocks=[Block(name=name, source_file=file) for file, name in files])
    return SimpleNamespace(data_store=SimpleNamespace(data=data, block_names=block_names or {}),
                           project_manager=SimpleNamespace(project=project),
                           block_to_project_file_map={i: i for i in range(len(files))})


def test_file_mode_keys_do_not_hold_the_file_name():
    rows = [["Hello", "Bye"]]
    a = _window(False, [("Zelda.z64", "Zelda")], rows, {"0": "Zelda"})
    b = _window(False, [("my copy (1).z64", "my copy (1)")], rows, {"0": "my copy (1)"})
    assert block_names_of(a) == block_names_of(b) == [("single_file", "0000")]
    assert build_index(block_names_of(a), rows).fingerprint() == build_index(block_names_of(b), rows).fingerprint()
    # the parts of one file: one key each, whatever the names are
    parts = [["a"], ["b"], ["c"]]
    named = _window(False, [("x.z64", "x")] * 3, parts, {"0": "Code", "1": "x (Part 2)", "2": "x (Part 3)"})
    other = _window(False, [("y.z64", "y")] * 3, parts, {"0": "Code", "1": "y (Part 2)", "2": "y (Part 3)"})
    assert block_names_of(named) == block_names_of(other) == [
        ("single_file", "0000"), ("single_file", "0001"), ("single_file", "0002")]
    assert block_names_of(named).labels == ["Code", "x (Part 2)", "x (Part 3)"]


def test_directory_mode_keys_count_the_blocks_of_each_file():
    win = _window(True, [("Shared/message.msbt", "message"), ("Shared/message.msbt", "extra"), ("rom", "rom")],
                  [["a"], ["b"], ["c"]], {"0": "message", "1": "extra", "2": "rom"})
    assert block_names_of(win) == [("Shared/message.msbt", "0000"), ("Shared/message.msbt", "0001"), ("rom", "0000")]


def test_a_rename_changes_no_key_and_no_fingerprint():
    rows = [["a"], ["b"]]
    files = [("Shared/message.msbt", "message"), ("Shared/message.msbt", "extra")]
    before = _window(True, files, rows, {"0": "message", "1": "extra"})
    renamed = _window(True, files, rows, {"0": "message", "1": "Menu texts"})
    renamed.project_manager.project.blocks[1].name = "Menu texts"
    assert block_names_of(before) == block_names_of(renamed)
    assert build_index(block_names_of(before), rows).fingerprint() == build_index(block_names_of(renamed), rows).fingerprint()
    index = build_index(block_names_of(renamed), rows)
    assert index.label("Shared/message.msbt", "0001") == "Menu texts"      # the label follows the rename


def test_two_blocks_with_one_key_are_refused():
    with pytest.raises(RepoError, match="same file and name"):
        build_index([("single_file", "0000"), ("single_file", "0000")], [["x"], ["y"]])


def test_hash_fingerprint_and_null_rule(tmp_path):
    assert src_hash("Hello") == "185f8db32271fe25"
    assert len(src_hash("")) == 16
    a, b = Person(tmp_path, "a"), Person(tmp_path, "b")
    assert a.index().fingerprint() == b.index().fingerprint()
    b.data[0][0] = "Hello!"
    assert a.index().fingerprint() != b.index().fingerprint()
    assert text_value("Hello", "Hello") is None and text_value("Привіт", "Hello") == "Привіт"
    a.set(MESSAGE, 0, "Hello")                      # typed back to the original: still untranslated
    assert value_at(a.snap(), 0, 0) is None


def test_login_rules():
    assert sanitize_login(" olena-ua_1 ") == "olena-ua_1"
    for bad in ("", "a b", "../x", "ім'я", "x" * 40, None):
        with pytest.raises(RepoError):
            sanitize_login(bad)


def test_duplicate_blocks_are_named_and_refused():
    names = [("a.msbt", "x"), ("a.msbt", "x"), ("b.msbt", "x")]
    assert duplicate_blocks(names) == [("a.msbt", "x")]
    with pytest.raises(RepoError, match="a.msbt / x"):
        build_index(names, [[], [], []])


def test_main_file_is_readable_json_with_ordered_blocks(tmp_path):
    owner, repo = Person(tmp_path, "owner"), tmp_path / "repo"
    publish(owner, repo)
    blocks = json.loads((repo / "main" / "Shared" / "message.msbt.json").read_text("utf-8"))["blocks"]
    assert list(blocks) == ["message", "extra"] and blocks["extra"][1]["src"] == src_hash("Two")


def test_files_round_trip_and_other_format_is_refused(tmp_path):
    repo = tmp_path / "repo"
    owner = Person(tmp_path, "owner")
    owner.set(ROM, 2, "Гамма")
    publish(owner, repo)
    assert store.read_collab(repo)["revision"] == 1
    assert [m.login for m in store.read_members(repo)] == ["boss", "olena", "taras", "watcher"]
    assert store.read_main(repo)["rom.z64"]["OoT messages"][2][1] == "Гамма"
    for name, read in (("collab.json", store.read_collab), ("members.json", store.read_members)):
        path = repo / name
        data = json.loads(path.read_text("utf-8"))
        path.write_text(json.dumps({**data, "format": 1}), "utf-8")
        with pytest.raises(RepoError, match="format 1"):
            read(repo)
    main = repo / "main" / "rom.z64.json"
    main.write_text(json.dumps({"format": 9, "file": "rom.z64", "blocks": {}}), "utf-8")
    with pytest.raises(RepoError, match="format 9"):
        store.read_main(repo)


def test_member_list_needs_one_owner_and_unique_logins(tmp_path):
    for members in ([store.Member("a", "translator")], [store.Member("a", "owner"), store.Member("b", "owner")],
                    [store.Member("a", "owner"), store.Member("A", "translator")], [store.Member("a b", "owner")]):
        with pytest.raises(RepoError):
            store.write_members(tmp_path, members)
    assert not (tmp_path / "members.json").exists()


def test_main_path_cannot_leave_the_repo(tmp_path):
    for bad in ("../x", "a/../../x", "/abs", "C:/x", "a\\b", "", "a//b"):
        with pytest.raises(RepoError):
            store.main_path(tmp_path, bad)
    with pytest.raises(RepoError):
        store.write_main(tmp_path / "repo", {"../escape": {"b": []}})
    assert not (tmp_path / "escape.json").exists()
    assert store.main_path(tmp_path, ".extracted/sources/a.msbt") == tmp_path / "main" / ".extracted" / "sources" / "a.msbt.json"


def test_atomic_writes_leave_no_temporary_files(tmp_path):
    store.write_base(tmp_path, store.Base(3, {"f": {"b": ["x", None]}}))
    before = (tmp_path / "collab" / "base.json").read_bytes()
    with pytest.raises(TypeError):
        store.write_base(tmp_path, store.Base(4, {"f": {"b": [object()]}}))
    assert (tmp_path / "collab" / "base.json").read_bytes() == before
    assert sorted(p.name for p in (tmp_path / "collab").iterdir()) == ["base.json"]
    assert store.read_base(tmp_path).files == {"f": {"b": ["x", None]}}


def _inbox(repo, login, **fields):
    data = {"format": 2, "login": login, "revision": 1, "changes": [], "approvals": []}
    data.update(fields)
    (repo / "inbox").mkdir(parents=True, exist_ok=True)
    (repo / "inbox" / f"{login}.json").write_text(json.dumps(data), "utf-8")


def _change(**fields):
    row = {"file": MESSAGE[0], "block": MESSAGE[1], "row": 0, "src": src_hash("Hello"), "base": None, "text": "Привіт"}
    row.update(fields)
    return row


def test_inbox_trust_boundary(tmp_path):
    repo, owner = tmp_path / "repo", Person(tmp_path, "owner")
    _inbox(repo, "olena", changes=[_change()])
    _inbox(repo, "ghost", changes=[_change()])                    # not a member
    _inbox(repo, "watcher", changes=[_change()])                                    # an observer
    (repo / "inbox" / "taras.json").write_text(json.dumps(
        {"format": 2, "login": "olena", "changes": []}), "utf-8")                  # file name != login
    (repo / "inbox" / "boss.json").write_text("{not json", "utf-8")
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert [(c.login, c.key, c.text) for c in result.changes] == [("olena", (MESSAGE[0], "message", 0), "Привіт")]
    reasons = {s.login: s.reason for s in result.skipped}
    assert set(reasons) == {"ghost", "watcher", "taras", "boss"}
    assert "not a member" in reasons["ghost"] and "may not send" in reasons["watcher"]
    assert "differs from the file name" in reasons["taras"] and "not valid JSON" in reasons["boss"]


def test_inbox_row_checks(tmp_path):
    repo, owner = tmp_path / "repo", Person(tmp_path, "owner")
    _inbox(repo, "olena", changes=[
        _change(file="../../etc/passwd"), _change(src="0" * 16), _change(row=99), _change(row=-1), _change(row=True),
        _change(src="short"), _change(text=5), {"file": "x"}, "junk", _change(row=2, src=src_hash("Bye")),
        _change(row=2, src=src_hash("Bye"), text="Знов")])
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert [c.key[2] for c in result.changes] == [2]
    assert len(result.skipped) == 10
    assert {s.reason for s in result.skipped} >= {"the row is not in this project",
                                                  "the original text of the row differs",
                                                  "the change has the wrong structure", "the row is listed twice"}


def test_inbox_with_a_wrong_structure_or_format_is_skipped_whole(tmp_path):
    repo, owner = tmp_path / "repo", Person(tmp_path, "owner")
    _inbox(repo, "olena", changes="nope")
    _inbox(repo, "taras", format=1, changes=[_change()])
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert result.changes == [] and len(result.skipped) == 2


def test_approvals_need_the_approve_right(tmp_path):
    repo, owner = tmp_path / "repo", Person(tmp_path, "owner")
    approval = {"login": "olena", "file": MESSAGE[0], "block": "message", "row": 0, "text_hash": src_hash("Привіт")}
    _inbox(repo, "taras", approvals=[approval, dict(approval, login="taras"), dict(approval, login="nobody")])
    _inbox(repo, "olena", approvals=[dict(approval, login="taras")])
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert [(a.approver, a.author) for a in result.approvals] == [("taras", "olena")]
    assert sum("may not approve" in s.reason for s in result.skipped) == 1
    assert sum("no other member" in s.reason for s in result.skipped) == 2
