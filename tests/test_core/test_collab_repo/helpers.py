"""Two people with the same game text and a repo folder between them (no Qt, no main window)."""
from pathlib import Path

from core.collab.repo import merge, store
from core.collab.repo.rows import build_index, make_snapshot

SENTINEL = "ORIGINAL-SENTINEL-TEXT"
NAMES = [("Shared/message.msbt", "message"), ("Shared/message.msbt", "extra"), ("rom.z64", "OoT messages")]
ORIGINALS = [["Hello", SENTINEL, "Bye"], ["One", "Two"], ["Alpha", "Beta", "Gamma"]]
MESSAGE, EXTRA, ROM = NAMES
MEMBERS = [store.Member("boss", "owner"), store.Member("olena", "translator"),
           store.Member("taras", "moderator"), store.Member("watcher", "observer")]
PROJECT = {"id": "p1", "name": "Test", "plugin": "x"}


class Person:
    def __init__(self, tmp_path: Path, name: str, names=NAMES, data=ORIGINALS):
        self.dir = tmp_path / name
        self.names = list(names)
        self.data = [list(b) for b in data]
        self.edits = {}
        self.file_texts = {}                       # the texts loaded from the translation file (edited_file_data)

    def snap(self):
        from_file = [[self.file_texts.get((b, s)) for s in range(len(rows))] for b, rows in enumerate(self.data)]
        return make_snapshot(self.names, [list(b) for b in self.data], from_file, dict(self.edits))

    def index(self):
        return build_index(self.names, self.data)

    def set(self, where, row, text):
        self.edits[(self.names.index(where), row)] = text

    def text(self, where, row):
        return self.snap().current(self.names.index(where), row)

    def apply(self, rows):
        for block, string, text in rows:
            self.edits[(block, string)] = text


def publish(person, repo, members=MEMBERS, decisions=None):
    old = store.read_collab(repo) if (Path(repo) / "collab.json").exists() else None
    plan = merge.plan_publish(person.snap(), person.index(), "owner", members, PROJECT, old,
                              store.read_reviews(repo), decisions or store.Decisions())
    merge.write_publish(repo, person.dir, plan)
    return plan


def plan_get(person, repo, login="olena"):
    return merge.plan_get(person.snap(), person.index(), store.read_collab(repo), store.read_main(repo),
                          store.read_base(person.dir), store.reviews_for(store.read_reviews(repo), login))


def get(person, repo, login="olena", take_theirs=()):
    plan = plan_get(person, repo, login)
    result = merge.finish_get(plan, take_theirs)
    person.apply(result.apply)
    store.write_base(person.dir, result.base)
    return plan, result


def send(person, repo, role="translator", login="olena", approvals=()):
    base = store.read_base(person.dir)
    inbox = merge.build_inbox(person.snap(), person.index(), base, role, login,
                              store.reviews_for(store.read_reviews(repo), login), list(approvals))
    store.write_inbox(repo, login, inbox)
    return inbox


def review(owner, repo, decisions=None):
    inboxes = store.read_inboxes(repo, store.read_members(repo), owner.index())
    rejected = merge.rejected_set(store.read_reviews(repo), decisions or store.Decisions())
    return merge.classify_inbox(owner.snap(), owner.index(), inboxes, rejected)
