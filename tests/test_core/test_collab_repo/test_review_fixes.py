"""Hardening of the repo folder core: hostile files, logins, roles, the accept-with-edit loop, file-loaded texts."""
import json
from pathlib import Path

import pytest

from core.collab.repo import merge, store
from core.collab.repo.rows import RepoError, sanitize_login, src_hash
from .helpers import (EXTRA, MEMBERS, MESSAGE, ORIGINALS, PROJECT, ROM, SENTINEL, Person, get, plan_get, publish,
                      review, send)

DEEP = "[" * 200000


def _world(tmp_path):
    repo = tmp_path / "repo"
    owner, member = Person(tmp_path, "owner"), Person(tmp_path, "member")
    owner.set(MESSAGE, 0, "Привіт")
    publish(owner, repo)
    get(member, repo)
    return repo, owner, member


def _repo_bytes(repo):
    return {p: p.read_bytes() for p in Path(repo).rglob("*") if p.is_file()}


# 1, 2 -------------------------------------------------------------------------------------------

def test_deeply_nested_json_is_skipped_or_refused(tmp_path):
    repo, owner, _member = _world(tmp_path)
    (repo / "inbox").mkdir()
    (repo / "inbox" / "olena.json").write_text(DEEP, "utf-8")
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert result.changes == [] and [s.reason for s in result.skipped] == ["the file is not valid JSON"]
    for name, read in (("collab.json", store.read_collab), ("members.json", store.read_members),
                       ("main/rom.z64.json", store.read_main)):
        (repo / name).write_text(DEEP, "utf-8")
        with pytest.raises(RepoError):
            read(repo)
    (owner.dir / "collab").mkdir(parents=True, exist_ok=True)
    (owner.dir / "collab" / "base.json").write_text(DEEP, "utf-8")
    with pytest.raises(RepoError):
        store.read_base(owner.dir)


def test_a_lone_surrogate_is_refused(tmp_path):
    repo, owner, _member = _world(tmp_path)
    bad = {"file": MESSAGE[0], "block": "message", "row": 2, "src": src_hash("Bye"), "base": None, "text": "\ud800"}
    good = dict(bad, row=1, src=src_hash(SENTINEL), text="Ок")
    (repo / "inbox").mkdir()
    (repo / "inbox" / "olena.json").write_text(json.dumps(
        {"format": 2, "login": "olena", "changes": [bad, good, dict(good, file="\ud800")]}), "utf-8")
    result = store.read_inboxes(repo, MEMBERS, owner.index())
    assert [c.text for c in result.changes] == ["Ок"]
    assert [s.reason for s in result.skipped] == ["the change has the wrong structure"] * 2
    main = repo / "main" / "rom.z64.json"
    main.write_text(json.dumps({"format": 2, "file": "rom.z64", "blocks": {"b": [{"src": src_hash("x"), "text": "\ud800"}]}}))
    with pytest.raises(RepoError):
        store.read_main(repo)


# 3 ----------------------------------------------------------------------------------------------

def test_publish_checks_everything_before_the_first_write(tmp_path):
    repo, owner, _member = _world(tmp_path)
    before = _repo_bytes(repo)
    for decisions in (store.Decisions({"../evil": [store.Rejection((*MESSAGE, 0), src_hash("x"))]}),
                      store.Decisions({"a b": []})):
        with pytest.raises(RepoError):
            publish(owner, repo, decisions=decisions)
    bad_names = Person(tmp_path, "bad", names=[("../x.msbt", "b")], data=[["a"]])
    with pytest.raises(RepoError):
        merge.plan_publish(bad_names.snap(), bad_names.index(), "owner", MEMBERS, PROJECT, None, {}, store.Decisions())
    assert _repo_bytes(repo) == before


def test_a_reviews_file_with_a_bad_name_is_ignored(tmp_path):
    repo, owner, _member = _world(tmp_path)
    (repo / "reviews").mkdir()
    (repo / "reviews" / "a b.json").write_text("{}", "utf-8")
    (repo / "reviews" / "CON.json").write_text("{}", "utf-8")
    assert store.read_reviews(repo) == {}
    publish(owner, repo)                                 # a later Publish is not poisoned


# 4 ----------------------------------------------------------------------------------------------

def test_inbox_file_name_must_be_an_ascii_login_and_unique_per_member(tmp_path):
    repo, owner, _member = _world(tmp_path)
    members = [store.Member("boss", "owner"), store.Member("kate", "translator"), store.Member("olena", "translator")]
    change = {"file": MESSAGE[0], "block": "message", "row": 0, "src": src_hash("Hello"), "base": None, "text": "x"}
    (repo / "inbox").mkdir()
    kelvin = "\u212aate"                                  # lower-cases to "kate"
    assert kelvin.lower() == "kate"
    (repo / "inbox" / f"{kelvin}.json").write_text(json.dumps(
        {"format": 2, "login": "kate", "changes": [change]}), "utf-8")
    result = store.read_inboxes(repo, members, owner.index())
    assert result.changes == [] and "not a member" in result.skipped[0].reason
    path = repo / "inbox" / "olena.json"                  # the same member twice (case-sensitive file systems)
    path.write_text(json.dumps({"format": 2, "login": "olena", "changes": [change]}), "utf-8")
    out, done = store.Inboxes(), set()
    by_login = {m.login.lower(): m for m in members}
    store._read_inbox(path, by_login, owner.index(), out, done)
    store._read_inbox(path, by_login, owner.index(), out, done)
    assert len(out.changes) == 1 and [s.reason for s in out.skipped] == ["the member has another inbox file"]


# 5 ----------------------------------------------------------------------------------------------

def test_accept_with_an_edit_loop(tmp_path):
    repo, owner, member = _world(tmp_path)
    member.set(EXTRA, 0, "P")
    send(member, repo)
    item, = review(owner, repo).items
    owner.set(EXTRA, 0, "E")                             # the owner accepts P as the edited text E
    decisions = store.Decisions()
    merge.accepted_with_edit(decisions, item)
    publish(owner, repo, decisions=decisions)
    listing = review(owner, repo)
    assert listing.items == [] and listing.already_rejected == 1          # P is not shown again
    plan = plan_get(member, repo)
    assert plan.conflicts == [] and plan.edited == 1 and plan.rejected == []     # not a conflict, not a rejection
    result = merge.finish_get(plan, [])
    assert result.apply == [(1, 0, "E")] and "1 accepted with an edit" in merge.get_message(plan, result)
    get(member, repo)                                    # takes the edit
    assert member.text(EXTRA, 0) == "E" and send(member, repo)["changes"] == []
    assert store.read_decisions(owner.dir).rejected == {}


# 6 ----------------------------------------------------------------------------------------------

def test_rejections_merge_case_insensitively_under_the_members_spelling(tmp_path):
    repo, owner, _member = _world(tmp_path)
    r1, r2 = store.Rejection((*MESSAGE, 0), src_hash("a")), store.Rejection((*MESSAGE, 1), src_hash("b"))
    plan = merge.plan_publish(owner.snap(), owner.index(), "owner", MEMBERS, PROJECT, store.read_collab(repo),
                              {"OLENA": [r1]}, store.Decisions({"olena": [r1, r2], "Olena": [r2]}))
    assert {k: len(v) for k, v in plan.reviews.items()} == {"olena": 2}
    assert store.reviews_for({"OLENA": [r1], "x": [r2]}, "olena") == [r1]


# 7 ----------------------------------------------------------------------------------------------

def test_texts_loaded_from_the_translation_file(tmp_path):
    repo = tmp_path / "repo"
    data = [["Hello", SENTINEL, "a\nb"]] + [list(b) for b in ORIGINALS[1:]]
    owner = Person(tmp_path, "owner", data=data)
    owner.file_texts = {(0, 0): "Hello", (0, 1): SENTINEL}                  # edited_file_data equal to the originals
    publish(owner, repo)
    assert [t for _s, t in store.read_main(repo)[MESSAGE[0]]["message"]] == [None, None, None]
    for path in repo.rglob("*"):
        if path.is_file():
            assert "Hello" not in path.read_text("utf-8") and SENTINEL not in path.read_text("utf-8")
    owner.file_texts[(0, 2)] = "a\r\nb"          # differs only by the line ending: the app compares exactly
    publish(owner, repo)
    assert store.read_main(repo)[MESSAGE[0]]["message"][2][1] == "a\r\nb"


# 8, 9, 10, 11 -----------------------------------------------------------------------------------

def test_unknown_roles_and_members_without_a_login(tmp_path):
    repo, owner, member = _world(tmp_path)
    for role in ("reviewer", "admin", None):
        with pytest.raises(RepoError, match="Unknown role"):
            store.write_members(tmp_path / "x", [store.Member("boss", "owner"), store.Member("a", role)])
        with pytest.raises(RepoError):
            send(member, repo, role=role)
        with pytest.raises(RepoError):
            merge.plan_publish(owner.snap(), owner.index(), role, MEMBERS, PROJECT, None, {}, store.Decisions())
    path = repo / "members.json"
    for members in ([{"role": "owner"}], [{"login": None, "role": "owner"}], [{"login": "a", "role": "reviewer"}]):
        path.write_text(json.dumps({"format": 2, "members": members}), "utf-8")
        with pytest.raises(RepoError):
            store.read_members(repo)


def test_windows_device_names_are_not_logins():
    for bad in ("CON", "con", "Nul", "AUX", "prn", "COM1", "lpt9"):
        with pytest.raises(RepoError):
            sanitize_login(bad)
    assert sanitize_login("com10") == "com10" and sanitize_login("console") == "console"


def test_collab_json_keeps_only_the_allow_listed_project_fields(tmp_path):
    repo, owner, _member = _world(tmp_path)
    plan = merge.plan_publish(owner.snap(), owner.index(), "owner", MEMBERS, dict(PROJECT, api_key="SECRET", path="C:/x"),
                              store.read_collab(repo), {}, store.Decisions())
    store.write_collab(repo, plan.collab)
    raw = (repo / "collab.json").read_text("utf-8")
    assert "SECRET" not in raw and "C:/x" not in raw
    assert store.read_collab(repo)["project"] == PROJECT


def test_the_inbox_carries_the_sanitised_login(tmp_path):
    repo, _owner, member = _world(tmp_path)
    inbox = merge.build_inbox(member.snap(), member.index(), store.read_base(member.dir), "translator", " olena ", [], [])
    assert inbox["login"] == "olena"
    with pytest.raises(RepoError):
        merge.build_inbox(member.snap(), member.index(), store.Base(), "translator", "../x", [], [])


# 12, and the two missing tests -----------------------------------------------------------------

def test_a_rejection_is_reported_only_while_the_text_is_the_rejected_one(tmp_path):
    repo, owner, member = _world(tmp_path)
    member.set(EXTRA, 1, "Bad")
    send(member, repo)
    item, = review(owner, repo).items
    publish(owner, repo, decisions=store.Decisions({"olena": [store.Rejection(item.key, item.text_hash, "no")]}))
    assert [r.reason for r in plan_get(member, repo).rejected] == ["no"]
    member.set(EXTRA, 1, "Better")
    assert plan_get(member, repo).rejected == []


def test_get_without_a_base_never_overwrites_the_members_own_text(tmp_path):
    repo = tmp_path / "repo"
    owner, member = Person(tmp_path, "owner"), Person(tmp_path, "member")
    owner.set(MESSAGE, 0, "Привіт")
    publish(owner, repo)
    member.set(MESSAGE, 0, "Вітаю")                       # own translation, no base.json yet
    member.set(ROM, 1, "Бета")                            # the shared text is untranslated here
    plan = plan_get(member, repo)
    assert plan.take == [] and [(c.pc, c.phone) for c in plan.conflicts] == [("Вітаю", "Привіт")]
    get(member, repo)                                     # the default decision keeps the member's text
    assert member.text(MESSAGE, 0) == "Вітаю" and member.text(ROM, 1) == "Бета"
    assert {c["row"] for c in send(member, repo)["changes"]} == {0, 1}


def test_two_members_propose_the_same_row(tmp_path):
    repo, owner, olena = _world(tmp_path)
    taras = Person(tmp_path, "taras")
    get(taras, repo, login="taras")
    olena.set(ROM, 0, "Ось")
    taras.set(ROM, 0, "Ось")
    send(olena, repo)
    send(taras, repo, role="moderator", login="taras")
    listing = review(owner, repo)
    assert sorted(i.login for i in listing.items) == ["olena", "taras"]
    owner.apply([(2, 0, "Ось")])
    after = review(owner, repo)
    assert after.items == [] and after.already_in == 2
    taras.set(ROM, 0, "Інакше")                            # a different proposal for the same row
    send(taras, repo, role="moderator", login="taras")
    only, = review(owner, repo).items
    assert (only.login, only.status, only.base) == ("taras", "conflict", "Alpha")


def test_publish_has_nothing_to_write_when_texts_members_and_decisions_are_unchanged(tmp_path):
    repo = tmp_path / "repo"
    owner = Person(tmp_path, "owner")
    publish(owner, repo)

    def plan(person=owner, members=MEMBERS):
        return merge.plan_publish(person.snap(), person.index(), "owner", members, PROJECT, store.read_collab(repo),
                                  store.read_reviews(repo), store.Decisions())

    def nothing(**kwargs):
        return merge.nothing_to_publish(plan(**kwargs), repo, owner.dir, store.Decisions())

    assert nothing()
    owner.set(("Shared/message.msbt", "message"), 0, "Привіт")
    assert not nothing()
    publish(owner, repo)
    assert nothing()
    assert not nothing(members=MEMBERS[:2])
    decided = store.Decisions(approvals=[store.Approval("olena", ("a", "b", 0), "h")])
    assert not merge.nothing_to_publish(plan(), repo, owner.dir, decided)


def test_publish_repairs_what_a_crash_or_damage_left(tmp_path):
    repo = tmp_path / "repo"
    owner = Person(tmp_path, "owner")
    publish(owner, repo)

    def nothing():
        plan = merge.plan_publish(owner.snap(), owner.index(), "owner", MEMBERS, PROJECT, store.read_collab(repo),
                                  store.read_reviews(repo), store.Decisions())
        return merge.nothing_to_publish(plan, repo, owner.dir, store.Decisions())

    assert nothing()
    base = store.read_base(owner.dir)                      # a crash between write_collab and write_base
    store.write_base(owner.dir, store.Base(base.revision - 1, base.files))
    assert not nothing()
    publish(owner, repo)
    assert nothing()
    collab = store.read_collab(repo)                       # a crash before write_collab: the old fingerprint stays
    store.write_collab(repo, dict(collab, source_fingerprint="0" * 64))
    assert not nothing()
    publish(owner, repo)
    main = repo / "main" / "rom.z64.json"                  # the same texts, an original text that changed
    data = json.loads(main.read_text("utf-8"))
    data["blocks"]["OoT messages"][0]["src"] = "0" * 16
    main.write_text(json.dumps(data), "utf-8")
    assert not nothing()
    publish(owner, repo)
    assert nothing()
    main.write_text("{ damaged", "utf-8")                  # a damaged main file: Publish must be able to rewrite it
    assert not nothing()
    publish(owner, repo)
    assert nothing()
