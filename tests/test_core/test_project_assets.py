"""A project holds its game's fonts and textures: check, collect, the family hook, the package round trip."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import project_assets as assets
from core.collab.repo import package, store
from core.project_manager import ProjectManager
from core.project_models import Block, Project
from plugins.zelda_tww.rules import GameRules

FONTS = [
    {"label": "Message font", "format": "bfn", "path": ["res/Msg/fontres.arc", "files/res/Msg/fontres.arc", "fontres.arc", "../fontres.arc"],
     "member": "*.bfn"},
    {"label": "Dialogue font", "format": "bffnt_wiiu", "path": "Font/CKing.bffnt"},
]
TEXTURES = [
    {"label": "Buttons", "kind": "button", "format": "bflim", "path": "Layout/Btn*.szs", "member": "timg/*.bflim"},
    {"label": "Plates", "kind": "button", "format": "bti", "path": "files/res/Msg/{acticon,scoperes}.arc"},
]


def put(path: Path, data: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def game_trees(root: Path):
    """A GameCube tree and a Wii U tree, each with a translated copy of one file."""
    gc, wiiu = root / "GC", root / "HD - Wii U"
    put(gc / "source" / "files" / "res" / "Msg" / "fontres.arc", b"orig-font")
    put(gc / "translation" / "files" / "res" / "Msg" / "fontres.arc", b"ua-font")
    put(gc / "source" / "files" / "res" / "Msg" / "acticon.arc")
    put(gc / "source" / "files" / "res" / "Msg" / "scoperes.arc")
    put(wiiu / "source" / "Font" / "CKing.bffnt", b"orig-king")
    put(wiiu / "translation" / "Font" / "CKing.bffnt", b"ua-king")
    put(wiiu / "source" / "Layout" / "Btn_00.szs")
    put(wiiu / "source" / "Layout" / "Btn_01.szs")
    return [(str(gc / "source"), str(gc / "translation")), (str(wiiu / "source"), str(wiiu / "translation"))]


def project(root: Path) -> dict:
    (root / "proj" / "source").mkdir(parents=True)
    (root / "proj" / "translation").mkdir()
    return {"source_path": str(root / "proj" / "source"), "translation_path": str(root / "proj" / "translation"),
            "is_directory_mode": True}


def statuses(entries):
    return {e.label: e.status for e in entries}


def test_check_tells_inside_outside_and_missing(tmp_path):
    meta = project(tmp_path)
    put(Path(meta["source_path"]) / "Font" / "CKing.bffnt")
    put(tmp_path / "proj" / "fontres.arc")                          # found through "../fontres.arc"
    entries = assets.check(FONTS, TEXTURES, meta)
    assert statuses(entries) == {"Message font": "outside", "Dialogue font": "inside", "Buttons": "missing",
                                 "Plates": "missing"}
    assert [e.kind for e in entries] == ["font", "font", "texture", "texture"]


def test_check_looks_at_the_fonts_folder_settings(tmp_path):
    meta = project(tmp_path)
    (tmp_path / "proj" / "fonts" / "dir").mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    entries = assets.check([], [], meta, {"fonts_dir_path": str(tmp_path / "proj" / "fonts" / "dir"),
                                          "orig_fonts_dir_path": str(tmp_path / "elsewhere")}, tmp_path / "proj")
    assert [(e.setting, e.status) for e in entries] == [("fonts_dir_path", "inside"), ("orig_fonts_dir_path", "outside")]
    assert assets.check([], [], meta, {"fonts_dir_path": str(tmp_path / "gone")}, tmp_path / "proj")[0].status == "missing"


def test_collect_puts_every_file_inside_so_no_descriptor_climbs_out(tmp_path):
    roots = game_trees(tmp_path)
    meta = project(tmp_path)
    entries = assets.check(FONTS, TEXTURES, meta)

    report = assets.collect(entries, meta, roots)

    source, translation = Path(meta["source_path"]), Path(meta["translation_path"])
    assert report.missing == [] and not report.stopped
    assert all(e.status == "inside" for e in assets.check(FONTS, TEXTURES, meta))
    assert (source / "files/res/Msg/fontres.arc").read_bytes() == b"orig-font"
    assert (translation / "files/res/Msg/fontres.arc").read_bytes() == b"ua-font"       # the translated counterpart
    assert (source / "Font/CKing.bffnt").read_bytes() == b"orig-king"
    assert (translation / "Font/CKing.bffnt").read_bytes() == b"ua-king"
    assert {p.name for p in (source / "Layout").iterdir()} == {"Btn_00.szs", "Btn_01.szs"}
    assert (source / "files/res/Msg/acticon.arc").is_file() and not (translation / "Layout").exists()
    assert not [p for p in tmp_path.rglob("*.part")]


def test_collect_never_overwrites_and_a_second_run_copies_nothing(tmp_path):
    roots = game_trees(tmp_path)
    meta = project(tmp_path)
    mine = put(Path(meta["translation_path"]) / "Font" / "CKing.bffnt", b"my-edit")
    entries = assets.check(FONTS, TEXTURES, meta)
    first = assets.collect(entries, meta, roots)
    assert mine.read_bytes() == b"my-edit" and first.copied
    assert assets.collect(assets.check(FONTS, TEXTURES, meta), meta, roots).copied == []


def test_collect_takes_a_file_found_outside_from_where_it_is(tmp_path):
    meta = project(tmp_path)
    put(tmp_path / "proj" / "fontres.arc", b"outside")
    entries = assets.check(FONTS[:1], [], meta)
    report = assets.collect(entries, meta, [])
    assert (Path(meta["source_path"]) / "fontres.arc").read_bytes() == b"outside" and report.copied == ["fontres.arc"]
    assert assets.check(FONTS[:1], [], meta)[0].status == "inside" and report.missing == []
    # source and translation folders are siblings: "../fontres.arc" reaches the file itself, which is no translated copy
    assert not (Path(meta["translation_path"]) / "fontres.arc").exists()


def test_collect_reports_what_it_could_not_find_and_stops_on_cancel(tmp_path):
    meta = project(tmp_path)
    entries = assets.check(FONTS, [], meta)
    report = assets.collect(entries, meta, [(str(tmp_path / "nowhere"), None)])
    assert report.missing == ["Message font", "Dialogue font"] and report.copied == []
    roots = game_trees(tmp_path)
    stopped = assets.collect(entries, meta, roots, cancelled=lambda: True)
    assert stopped.stopped and stopped.copied == [] and not (Path(meta["source_path"]) / "Font").exists()


def test_collect_copies_a_fonts_folder_into_the_project(tmp_path):
    meta = project(tmp_path)
    put(tmp_path / "fonts_elsewhere" / "a.bfn", b"font")
    entries = assets.check([], [], meta, {"fonts_dir_path": str(tmp_path / "fonts_elsewhere")}, tmp_path / "proj")
    report = assets.collect(entries, meta, [], tmp_path / "proj")
    assert report.settings == {"fonts_dir_path": str(tmp_path / "proj" / "fonts" / "dir")}
    assert (tmp_path / "proj" / "fonts" / "dir" / "a.bfn").read_bytes() == b"font" and report.missing == []


def test_the_roots_of_a_folder_the_user_picked(tmp_path):
    game_trees(tmp_path)
    roots = assets.roots_in_folder(tmp_path)
    assert roots[0] == (str(tmp_path), None)
    assert (str(tmp_path / "GC" / "source"), str(tmp_path / "GC" / "translation")) in roots


# ------------------------------------------------------------------ the Wind Waker family

def family_layout(root: Path) -> Path:
    """root/family.json, the family project root/fam and the two game trees; returns the family project folder."""
    game_trees(root)
    put(root / "GC" / "source" / "files" / "res" / "Msg" / "bmgres.arc")
    put(root / "HD - Wii U" / "source" / "Message" / "a.msbt")
    for folder in ("gc_proj", "fam"):
        (root / folder).mkdir()
    put(root / "fam" / "source" / "Shared" / "a.msbt", b"MsgStdBn")
    put(root / "fam" / "source" / "HD only" / "b.msbt", b"MsgStdBn")
    (root / "fam" / "translation").mkdir()
    (root / "family.json").write_text(json.dumps({
        "gc_project": "gc_proj", "family_project": {"dir": "fam", "source": "fam/source", "translation": "fam/translation"},
        "sources": ["GC/source/files/res/Msg", "HD - Wii U/source/Message"],
        "gc_translation": "GC/translation/files/res/Msg"}), encoding="utf-8")
    return root / "fam"


def holder(project_dir: Path, source: Path):
    meta = {"source_path": str(source)}
    return SimpleNamespace(project_manager=SimpleNamespace(project_dir=str(project_dir),
                                                           project=SimpleNamespace(metadata=meta)))


def test_the_hook_names_the_game_trees_of_a_family_project(tmp_path):
    fam = family_layout(tmp_path)
    expected = [(str((tmp_path / "GC" / "source").resolve()), str((tmp_path / "GC" / "translation").resolve())),
                (str((tmp_path / "HD - Wii U" / "source").resolve()), str((tmp_path / "HD - Wii U" / "translation").resolve()))]
    assert GameRules().get_asset_search_roots(str(fam)) == expected
    assert GameRules().get_asset_search_roots(str(tmp_path / "gc_proj")) == []      # the GameCube project is no family project
    assert GameRules().get_asset_search_roots("") == []


def test_a_family_project_lists_the_wii_u_files_and_a_plain_one_does_not(tmp_path):
    fam = family_layout(tmp_path)
    plain = GameRules(holder(tmp_path / "plain", tmp_path / "plain" / "source"))
    family = GameRules(holder(fam, fam / "source"))
    labels = lambda rules: {d["label"] for d in rules.get_font_sources()}
    assert "Dialogue font (CKingMsg)" in labels(family) and "Dialogue font (CKingMsg)" not in labels(plain)
    assert {d["label"] for d in family.get_texture_sources()} > {d["label"] for d in plain.get_texture_sources()}
    # a member's copy has no family.json, only the message folders
    member = tmp_path / "member"
    put(member / "source" / "Shared" / "a.msbt")
    assert "Dialogue font (CKingMsg)" in labels(GameRules(holder(member, member / "source")))


def test_collecting_into_a_family_project_gives_every_descriptor_a_file_and_adds_no_block(tmp_path):
    fam = family_layout(tmp_path)
    rules = GameRules(holder(fam, fam / "source"))
    manager = ProjectManager()
    assert manager.create_new_project(fam, "Family", "zelda_tww", source_path=str(fam / "source"),
                                      translation_path=str(fam / "translation"), is_directory_mode=True)
    rules.mw.project_manager = manager
    manager.sync_project_files(plugin=rules)
    before = sorted(b.source_file for b in manager.project.blocks)
    assert before == ["HD only/b.msbt", "Shared/a.msbt"]
    meta = dict(manager.project.metadata)
    fonts, textures = rules.get_font_sources(), rules.get_texture_sources()
    fonts.append({"label": "Notes", "format": "raw", "path": "Layout/notes.json"})    # a text file, copied like a font
    put(tmp_path / "HD - Wii U" / "source" / "Layout" / "notes.json", b'["a"]')

    report = assets.collect(assets.check(fonts, textures, meta), meta, rules.get_asset_search_roots(str(fam)))

    assert (fam / "source" / "Layout" / "notes.json").is_file() and (fam / "source" / "files" / "res" / "Msg" / "fontres.arc").is_file()
    assert "Notes" not in report.missing
    manager.sync_project_files(plugin=rules)
    assert sorted(b.source_file for b in manager.project.blocks) == before


def test_the_family_roots_do_not_depend_on_the_order_of_the_sources(tmp_path):
    fam = family_layout(tmp_path)
    expected = GameRules().get_asset_search_roots(str(fam))
    config = json.loads((tmp_path / "family.json").read_text(encoding="utf-8"))
    config["sources"].reverse()                       # the Wii U folder first
    (tmp_path / "family.json").write_text(json.dumps(config), encoding="utf-8")
    assert len(expected) == 2 and GameRules().get_asset_search_roots(str(fam)) == expected


def test_the_family_answer_is_kept_for_one_project_object_and_never_before_one_exists(tmp_path):
    fam = tmp_path / "fam"
    wizard = holder(fam, fam / "source")
    wizard.project_manager.project = None                       # the wizard: no project object yet
    rules = GameRules(wizard)
    assert rules.includes_source_file("sys/main.dol")          # no family yet: any file may be text
    family_layout(tmp_path)
    assert not rules.includes_source_file("sys/main.dol") and not rules.includes_source_file("files/opening.bnr")
    assert rules.includes_source_file("Shared/a.msbt")

    plain = tmp_path / "plain"
    rules = GameRules(holder(plain, plain / "source"))
    assert rules.includes_source_file("sys/main.dol")          # a plain project: the "no" is kept, not asked again
    (plain / "source" / "Shared").mkdir(parents=True)
    assert rules.includes_source_file("sys/main.dol")
    rules.mw.project_manager.project = SimpleNamespace(metadata={"source_path": str(plain / "source")})   # a reload
    assert not rules.includes_source_file("sys/main.dol")


def test_the_translation_of_a_text_block_is_never_replaced_from_a_game_folder(tmp_path):
    """In a plain Wind Waker project ``sys/main.dol`` and ``files/opening.bnr`` are font and texture descriptors and
    also text blocks (disc error messages, banner texts): the owner's translation must survive an update."""
    meta = project(tmp_path)
    source, translation = Path(meta["source_path"]), Path(meta["translation_path"])
    game = tmp_path / "game"
    for rel in ("sys/main.dol", "files/opening.bnr"):
        put(source / rel, b"orig")
        put(translation / rel, b"my translation")
        put(game / "source" / rel, b"orig-v2")
        put(game / "translation" / rel, b"their translation")
    descriptors = [{"label": "Main", "format": "dol", "path": "sys/main.dol"},
                   {"label": "Banner", "format": "bnr", "path": "files/opening.bnr"}]
    roots = [(str(game / "source"), str(game / "translation"))]
    blocks = [Block(name="Main", source_file="sys/main.dol", translation_file="sys/main.dol"),
              Block(name="Banner", source_file="files/opening.bnr", translation_file="files/opening.bnr")]
    protected = assets.project_text_files(blocks, meta)

    assert set(statuses(assets.check(descriptors, [], meta, search_roots=roots)).values()) == {"differs"}   # the old answer
    entries = assets.check(descriptors, [], meta, search_roots=roots, protected=protected)

    assert set(statuses(entries).values()) == {"inside"}
    assert assets.update_from_roots(entries).copied == []
    # an entry that names a project text file anyway (built by hand) is refused by the update itself
    forced = [assets.Entry("Main", "font", "differs", [], updates=[(game / "translation" / "sys/main.dol",
                                                                   translation / "sys" / "main.dol")],
                           protected=protected, bases=(source, translation))]
    report = assets.update_from_roots(forced)
    assert report.copied == [] and report.failed == [str(translation / "sys" / "main.dol")]
    assert (translation / "sys" / "main.dol").read_bytes() == b"my translation"
    assert (translation / "files" / "opening.bnr").read_bytes() == b"my translation"


def test_a_member_of_an_archive_block_protects_the_archive_itself(tmp_path):
    meta = project(tmp_path)
    block = Block(name="inner", source_file=".extracted/sources/files/res/Msg/bmgres.arc/message.bmg",
                  translation_file=".extracted/translation/files/res/Msg/bmgres.arc/message.bmg",
                  metadata={"archive_rel_path": "files/res/Msg/bmgres.arc"})
    protected = assets.project_text_files([block], meta)
    assert assets._key(Path(meta["translation_path"]) / "files/res/Msg/bmgres.arc") in protected


def test_an_update_goes_on_after_a_file_that_fails_and_names_it(tmp_path):
    source = tmp_path / "game"
    theirs = [put(source / f"{n}.bin", n.encode()) for n in "abc"]
    mine = [put(tmp_path / "proj" / "a.bin", b"old"), tmp_path / "proj" / "b.bin", put(tmp_path / "proj" / "c.bin", b"old")]
    mine[1].mkdir(parents=True)                                  # a folder where a file should be: the rename fails
    entry = assets.Entry("Files", "font", "differs", updates=list(zip(theirs, mine)))

    report = assets.update_from_roots([entry])

    assert report.copied == ["a.bin", "c.bin"] and report.failed == [str(mine[1])] and not report.stopped
    assert mine[0].read_bytes() == b"a" and mine[2].read_bytes() == b"c" and not list(tmp_path.rglob("*.part"))


def test_an_update_stopped_in_the_middle_reports_what_it_did(tmp_path):
    theirs = [put(tmp_path / "game" / f"{n}.bin", n.encode()) for n in "abc"]
    mine = [put(tmp_path / "proj" / f"{n}.bin", b"old") for n in "abc"]
    entry = assets.Entry("Files", "font", "differs", updates=list(zip(theirs, mine)))
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 1                                    # the user cancels while the second file is next

    report = assets.update_from_roots([entry], cancelled)

    assert report.stopped and report.copied == ["a.bin"]
    assert mine[0].read_bytes() == b"a" and mine[1].read_bytes() == b"old" and mine[2].read_bytes() == b"old"


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
def test_a_translation_folder_that_is_a_link_is_not_written_through(tmp_path):
    meta = project(tmp_path)
    put(Path(meta["source_path"]) / "Font" / "CKing.bffnt", b"orig-king")
    outside = tmp_path / "outside"
    put(outside / "CKing.bffnt", b"not mine")
    _junction(Path(meta["translation_path"]) / "Font", outside)
    game = tmp_path / "game"
    put(game / "source" / "Font" / "CKing.bffnt", b"orig-king-v2")
    put(game / "translation" / "Font" / "CKing.bffnt", b"ua-king-v2")
    roots = [(str(game / "source"), str(game / "translation"))]

    entry = assets.check(FONTS[1:], [], meta, search_roots=roots)[0]

    assert entry.status == "linked"
    mine = Path(meta["translation_path"]) / "Font" / "CKing.bffnt"
    forced = assets.Entry("Font", "font", "differs", updates=[(game / "translation" / "Font" / "CKing.bffnt", mine)],
                          bases=(Path(meta["source_path"]), Path(meta["translation_path"])))
    report = assets.update_from_roots([forced])
    assert report.copied == [] and report.failed == [str(mine)]
    assert (outside / "CKing.bffnt").read_bytes() == b"not mine"
    assert (Path(meta["source_path"]) / "Font" / "CKing.bffnt").read_bytes() == b"orig-king"


def _junction(link: Path, target: Path) -> None:
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
def test_collect_does_not_follow_links_under_a_search_root(tmp_path):
    meta = project(tmp_path)
    secret = tmp_path / "secret"
    put(secret / "CKing.bffnt", b"private")
    root = tmp_path / "game"
    (root / "source").mkdir(parents=True)
    _junction(root / "source" / "Font", secret)             # the game folder reaches the file through a link
    report = assets.collect(assets.check(FONTS[1:], [], meta), meta, [(str(root / "source"), None)])
    assert report.missing == ["Dialogue font"] and not (Path(meta["source_path"]) / "Font").exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
def test_a_linked_folder_inside_the_project_has_its_own_status(tmp_path):
    meta = project(tmp_path)
    put(tmp_path / "elsewhere" / "CKing.bffnt")
    _junction(Path(meta["source_path"]) / "Font", tmp_path / "elsewhere")
    entry = assets.check(FONTS[1:], [], meta)[0]
    assert entry.status == "linked" and "Dialogue font" in assets.missing_text([entry])
    assert assets.collect([entry], meta, []).missing == ["Dialogue font"]


def test_a_project_copy_that_went_stale_is_found_and_replaced(tmp_path):
    roots = game_trees(tmp_path)
    meta = project(tmp_path)
    assets.collect(assets.check(FONTS, TEXTURES, meta), meta, roots)
    source, translation = Path(meta["source_path"]), Path(meta["translation_path"])
    assert statuses(assets.check(FONTS, TEXTURES, meta, search_roots=roots))["Message font"] == "inside"
    put(Path(roots[0][0]) / "files" / "res" / "Msg" / "fontres.arc", b"orig-font-v2")        # the owner edits the game folder
    put(Path(roots[0][1]) / "files" / "res" / "Msg" / "fontres.arc", b"ua-font-v2")
    entries = assets.check(FONTS, TEXTURES, meta, search_roots=roots)
    assert statuses(entries)["Message font"] == "differs" and statuses(entries)["Dialogue font"] == "inside"
    assert assets.missing_text(entries) == "" and (source / "files/res/Msg/fontres.arc").read_bytes() == b"orig-font"
    assert assets.collect(entries, meta, roots).copied == []                 # collect never overwrites

    report = assets.update_from_roots(entries)

    assert (source / "files/res/Msg/fontres.arc").read_bytes() == b"orig-font-v2"
    assert (translation / "files/res/Msg/fontres.arc").read_bytes() == b"ua-font-v2"
    assert report.copied == ["fontres.arc", "fontres.arc"] and not list(tmp_path.rglob("*.part"))
    assert set(statuses(assets.check(FONTS, TEXTURES, meta, search_roots=roots)).values()) == {"inside"}


def test_update_stops_on_cancel_and_leaves_the_old_files(tmp_path):
    roots = game_trees(tmp_path)
    meta = project(tmp_path)
    assets.collect(assets.check(FONTS, TEXTURES, meta), meta, roots)
    put(Path(roots[1][0]) / "Font" / "CKing.bffnt", b"new-king")
    entries = assets.check(FONTS, TEXTURES, meta, search_roots=roots)
    assert assets.update_from_roots(entries, cancelled=lambda: True).stopped
    assert (Path(meta["source_path"]) / "Font" / "CKing.bffnt").read_bytes() == b"orig-king"


# ------------------------------------------------------------------ the package carries them

def test_a_package_made_after_collect_gives_the_member_every_file(tmp_path):
    roots = game_trees(tmp_path)
    meta = project(tmp_path)
    put(Path(meta["source_path"]) / "Shared" / "message.msbt", b"orig")
    assets.collect(assets.check(FONTS, TEXTURES, meta), meta, roots)
    owner = Project(name="Family", plugin_name="zelda_tww")
    owner.metadata.update(meta)
    collab = {"project": {"id": "p", "name": "Family", "plugin": "zelda_tww"}, "source_fingerprint": "f" * 64,
              "revision": 1, "repos": {"translation": "", "patch_gc": "", "patch_hd": ""}}
    repo = tmp_path / "repo"
    store.write_collab(repo, collab)
    zip_path = package.export_package(tmp_path / "pkg.zip", owner, tmp_path / "proj", collab, store.Base(1, {}))

    imported = package.import_package(zip_path, tmp_path / "member", repo, "olena")

    entries = assets.check(FONTS, TEXTURES, imported.metadata, imported.settings, imported.project_dir)
    assert [e.status for e in entries] == ["inside"] * 4
    assert (tmp_path / "member" / "translation" / "Font" / "CKing.bffnt").read_bytes() == b"ua-king"
    assert assets.missing_text(entries) == ""


def test_missing_text_names_the_count_and_the_first_labels():
    entries = [assets.Entry(f"F{i}", "font", "missing") for i in range(5)] + [assets.Entry("Ok", "font", "inside")]
    text = assets.missing_text(entries)
    assert text.startswith("5 fonts or textures") and "F0, F1, F2 and 2 more" in text
