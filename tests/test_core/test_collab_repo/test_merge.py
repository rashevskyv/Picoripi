"""Publish, Get, Send and the owner's review, with two people and one repo folder."""
import json

import pytest

from core.collab.repo import merge, store
from core.collab.repo.rows import Cancelled, RepoError, src_hash
from .helpers import EXTRA, MEMBERS, MESSAGE, ROM, SENTINEL, Person, get, plan_get, publish, review, send


def _world(tmp_path):
    repo = tmp_path / "repo"
    owner, member = Person(tmp_path, "owner"), Person(tmp_path, "member")
    owner.set(MESSAGE, 0, "Привіт")
    owner.set(MESSAGE, 2, "Бувай")
    owner.set(ROM, 0, "Альфа")
    publish(owner, repo)
    return repo, owner, member


def test_publish_never_writes_an_original_text(tmp_path):
    repo, owner, _member = _world(tmp_path)
    owner.set(EXTRA, 0, "One")                       # typed back to the original
    publish(owner, repo)
    files = [p for p in repo.rglob("*") if p.is_file()]
    assert {p.relative_to(repo).as_posix() for p in files} >= {
        "collab.json", "members.json", "main/Shared/message.msbt.json", "main/rom.z64.json"}
    for path in files:
        raw = path.read_text("utf-8")
        for original in (SENTINEL, '"Beta"', '"Gamma"', '"Two"', '"One"'):
            assert original not in raw, path
    main = store.read_main(repo)
    assert main[MESSAGE[0]]["message"][1][1] is None and main[MESSAGE[0]]["extra"][0][1] is None
    assert main[MESSAGE[0]]["message"][0] == (src_hash("Hello"), "Привіт")
    assert store.read_collab(repo)["revision"] == 2 and not list(repo.rglob("*.tmp"))


def test_only_the_owner_publishes(tmp_path):
    repo, owner, _member = _world(tmp_path)
    with pytest.raises(RepoError):
        merge.plan_publish(owner.snap(), owner.index(), "translator", MEMBERS, {}, None, {}, store.Decisions())


def test_get_takes_then_has_nothing_left(tmp_path):
    repo, _owner, member = _world(tmp_path)
    plan, result = get(member, repo)
    assert result.taken == 3 and plan.conflicts == [] and plan.unknown == 0
    assert member.text(MESSAGE, 0) == "Привіт" and member.text(MESSAGE, 1) == SENTINEL
    assert member.text(ROM, 0) == "Альфа" and store.read_base(member.dir).revision == 1
    plan, result = get(member, repo)
    assert result.apply == [] and plan.accepted == 0
    assert "Got revision 1: 0 texts taken" in merge.get_message(plan, result)


def test_get_conflict_keep_mine_or_take_theirs(tmp_path):
    repo, owner, member = _world(tmp_path)
    get(member, repo)
    member.set(MESSAGE, 0, "Вітаю")
    owner.set(MESSAGE, 0, "Здоров")
    publish(owner, repo)
    plan = plan_get(member, repo)
    assert [(c.pc, c.phone, c.original) for c in plan.conflicts] == [("Вітаю", "Здоров", "Hello")]
    key = plan.conflicts[0].key
    mine = merge.finish_get(plan, [])
    assert mine.apply == [] and mine.kept == 1 and mine.base.revision == 2
    theirs = merge.finish_get(plan, [key])
    assert theirs.apply == [(0, 0, "Здоров")] and theirs.replaced == 1
    get(member, repo)                                # keep mine: the row stays an open change, base is the new main
    assert member.text(MESSAGE, 0) == "Вітаю"
    change, = send(member, repo)["changes"]
    assert (change["row"], change["base"], change["text"]) == (0, "Здоров", "Вітаю")


def test_planning_a_get_changes_nothing_and_can_be_cancelled(tmp_path):
    repo, owner, member = _world(tmp_path)
    get(member, repo)
    owner.set(MESSAGE, 2, "Хай")
    publish(owner, repo)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    texts = dict(member.edits)
    plan_get(member, repo)                           # the user cancels the dialog: nothing else is called
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} and texts == member.edits
    with pytest.raises(Cancelled):
        merge.plan_get(member.snap(), member.index(), store.read_collab(repo), store.read_main(repo),
                       store.read_base(member.dir), [], cancelled=lambda: True)


def test_get_skips_stale_and_unknown_rows_and_refuses_another_game_text(tmp_path):
    repo, owner, member = _world(tmp_path)
    main = store.read_main(repo)
    main[MESSAGE[0]]["message"][0] = (src_hash("another original"), "Чуже")
    main[MESSAGE[0]]["ghost"] = [(src_hash("x"), "Привид")]
    store.write_main(repo, main)
    plan = plan_get(member, repo)
    assert plan.unknown == 2 and (0, 0, "Чуже") not in plan.take
    member.data[1][0] = "Uno"                        # a different game text
    with pytest.raises(RepoError, match="differs from the shared one"):
        plan_get(member, repo)


def test_own_changes_accepted_and_rejected_are_reported(tmp_path):
    repo, owner, member = _world(tmp_path)
    get(member, repo)
    member.set(MESSAGE, 2, "Па-па")
    member.set(ROM, 1, "Бета!")
    member.set(EXTRA, 1, "Два!")
    send(member, repo)
    items = {i.key: i for i in review(owner, repo).items}
    assert len(items) == 3 and all(i.status == "clean" for i in items.values())
    owner.set(MESSAGE, 2, "Па-па")                   # accepted as it is
    reject = items[(ROM[0], ROM[1], 1)]
    decisions = store.Decisions({"olena": [store.Rejection(reject.key, reject.text_hash, "too long")]})
    publish(owner, repo, decisions=decisions)
    plan, _result = get(member, repo)
    assert plan.accepted == 1 and [r.reason for r in plan.rejected] == ["too long"]
    # the rejected text is not sent again; the other open change stays
    assert [(c["block"], c["row"]) for c in send(member, repo)["changes"]] == [("extra", 1)]
    assert not store.read_decisions(owner.dir).rejected


def test_send_rules(tmp_path):
    repo, _owner, member = _world(tmp_path)
    get(member, repo)
    assert send(member, repo)["changes"] == [] and send(member, repo)["revision"] == 1
    with pytest.raises(RepoError):
        send(member, repo, role="observer", login="watcher")
    assert not (repo / "inbox" / "watcher.json").exists()
    member.set(MESSAGE, 0, "Привіт")                 # back to the shared text: nothing to send
    assert send(member, repo)["changes"] == []
    approval = store.Approval("olena", (MESSAGE[0], "message", 2), src_hash("x"))
    assert send(member, repo, approvals=[approval])["approvals"] == []       # a translator cannot approve
    assert len(send(member, repo, role="moderator", login="taras", approvals=[approval])["approvals"]) == 1


def test_review_classification(tmp_path):
    repo, owner, member = _world(tmp_path)
    get(member, repo)
    member.set(MESSAGE, 0, "Вітаю")                  # the owner changed this row meanwhile: a conflict
    member.set(MESSAGE, 2, "Хай")                    # the owner types the same: already in
    member.set(ROM, 1, "Бета")                       # clean
    member.set(ROM, 2, "Гама")                       # rejected earlier
    send(member, repo)
    owner.set(MESSAGE, 0, "Здоров")
    owner.set(MESSAGE, 2, "Хай")
    rejected_hash = src_hash("Гама")
    decisions = store.Decisions({"olena": [store.Rejection((ROM[0], ROM[1], 2), rejected_hash)]})
    listing = review(owner, repo, decisions)
    assert {(i.key[1], i.key[2]): i.status for i in listing.items} == {("message", 0): "conflict",
                                                                     ("OoT messages", 1): "clean"}
    assert listing.already_in == 1 and listing.already_rejected == 1
    row = next(i for i in listing.items if i.status == "conflict")
    assert (row.base, row.mine, row.proposal) == ("Привіт", "Здоров", "Вітаю")
    clean = next(i for i in listing.items if i.status == "clean")
    assert clean.base == "Beta"                      # an untranslated base shows the original text


def test_moderator_approval_is_attached_and_a_translator_one_is_ignored(tmp_path):
    repo, owner, member = _world(tmp_path)
    get(member, repo)
    member.set(ROM, 1, "Бета")
    send(member, repo)
    key = (ROM[0], ROM[1], 1)
    approval = store.Approval("olena", key, src_hash("Бета"))
    send(Person(tmp_path, "mod"), repo, role="moderator", login="taras", approvals=[approval])
    inbox = store.read_inboxes(repo, MEMBERS, owner.index())            # approvals a translator wrote by hand
    olena = repo / "inbox" / "olena.json"
    data = json.loads(olena.read_text("utf-8"))
    data["approvals"] = [{"login": "taras", "file": key[0], "block": key[1], "row": key[2],
                          "text_hash": src_hash("Бета")}]
    olena.write_text(json.dumps(data), "utf-8")
    listing = review(owner, repo)
    item, = listing.items
    assert inbox.approvals and item.approved_by == ["taras"]
    assert [s.reason for s in listing.skipped] == ["this role may not approve"]


def test_two_members_round_trip(tmp_path):
    repo, owner, member = _world(tmp_path)
    other = Person(tmp_path, "other")
    get(member, repo)
    get(other, repo, login="taras")
    member.set(EXTRA, 0, "Один")
    send(member, repo)
    item, = review(owner, repo).items
    owner.apply([(item.block, item.string, item.proposal)])
    publish(owner, repo)
    plan, _result = get(other, repo, login="taras")
    assert other.text(EXTRA, 0) == "Один" and plan.unknown == 0
    plan, _result = get(member, repo)
    assert plan.accepted == 1
