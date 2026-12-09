"""Keys, hashes, the null rule, logins, the file formats and the trust boundary of the inbox."""
import json
from types import SimpleNamespace

import pytest

from core.collab.repo import merge, store
from core.collab.repo.rows import (RepoError, block_names_of, build_index, duplicate_blocks, sanitize_login, src_hash,
                                   text_value, value_at)
from core.project_models import Block, Project
from .helpers import EXTRA, MEMBERS, MESSAGE, ROM, Person, publish, send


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
    assert block_names_of(a) == block_names_of(b) == [("single_file", "block")]
    assert build_index(block_names_of(a), rows).fingerprint() == build_index(block_names_of(b), rows).fingerprint()
    # parts: a plugin's own names stay, the fallback "<stem> (Part n)" loses the stem
    parts = [["a"], ["b"], ["c"]]
    named = _window(False, [("x.z64", "x")] * 3, parts, {"0": "Code", "1": "x (Part 2)", "2": "x (Part 3)"})
    other = _window(False, [("y.z64", "y")] * 3, parts, {"0": "Code", "1": "y (Part 2)", "2": "y (Part 3)"})
    assert block_names_of(named) == block_names_of(other) == [
        ("single_file", "Code"), ("single_file", "block (Part 2)"), ("single_file", "block (Part 3)")]


def test_directory_mode_keys_stay_as_they_were():
    win = _window(True, [("Shared/message.msbt", "message"), ("rom", "rom")], [["a"], ["b"]],
                  {"0": "message", "1": "rom"})
    assert block_names_of(win) == [("Shared/message.msbt", "message"), ("rom", "rom")]


def test_two_blocks_with_one_key_are_refused():
    win = _window(False, [("a.z64", "a"), ("b.z64", "b")], [["x"], ["y"]], {"0": "a", "1": "b"})
    with pytest.raises(RepoError, match="same file and name"):      # both become single_file / block
        build_index(block_names_of(win), win.data_store.data)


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


def test_renamed_block_never_misapplies(tmp_path):
    owner, member = Person(tmp_path, "owner"), Person(tmp_path, "member")
    repo = tmp_path / "repo"
    owner.set(EXTRA, 0, "Один")
    publish(owner, repo)
    member.names[1] = (EXTRA[0], "renamed")         # the user renamed Block.name locally
    with pytest.raises(RepoError):                  # the fingerprint covers block names: Get is refused
        merge.plan_get(member.snap(), member.index(), store.read_collab(repo), store.read_main(repo),
                       store.Base(), [])
    collab = dict(store.read_collab(repo), source_fingerprint=member.index().fingerprint())
    plan = merge.plan_get(member.snap(), member.index(), collab, store.read_main(repo), store.Base(), [])
    assert plan.take == [] and plan.conflicts == [] and plan.unknown == 2    # rows unknown, nothing applied
    member.set((EXTRA[0], "renamed"), 1, "Два")
    send(member, repo)                              # its change names a block the owner does not have
    inboxes = store.read_inboxes(repo, MEMBERS, owner.index())
    assert inboxes.changes == [] and "not in this project" in inboxes.skipped[0].reason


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
