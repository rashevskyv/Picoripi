"""Wind Waker family on the real message folders: counts, the derived tag table, round trips, the project.

Skipped on a machine without the unpacked game. The counts are the ones the plan prints; a change here means the
recognition, the tag table or the link alignment changed.
"""
import json
import os
from pathlib import Path

import pytest

from plugins.common.msbt import Msbt
from plugins.zelda_ww import family as fam
from plugins.zelda_ww.family import command_project
from plugins.zelda_tww.rules import GameRules
from plugins.zelda_ww import family_tags as ft
from plugins.zelda_ww.tags import from_editor, to_editor

GC_MSG = Path(os.environ.get("PICORIPI_ROMHACKING", "RomHacking"), "Zelda/Wind Waker/GC/source/files/res/Msg")
HD_MSG = Path(os.environ.get("PICORIPI_ROMHACKING", "RomHacking"), "Zelda/Wind Waker/HD - Wii U/source/Message")
needs_game = pytest.mark.skipif(not (GC_MSG.is_dir() and HD_MSG.is_dir()),
                                reason="the unpacked Wind Waker message folders are not on this machine")


@pytest.fixture(scope="module")
def scan():
    return fam.scan_family([str(GC_MSG), str(HD_MSG)])


@needs_game
def test_plan_counts(scan):
    assert scan.plan().base == "gc"
    assert [m.key for m in scan.plan().members] == ["gc", "hd"]
    assert fam.count_units(scan) == {"base": 4426, "HD only": 1608, "linked": 3432}


@needs_game
def test_committed_tag_table_is_the_derivation_of_the_real_files():
    gc_units, hd_units = ft._ids_from_folders(GC_MSG, HD_MSG)
    derived = ft.derive(ft.id_pairs(gc_units, hd_units))
    assert derived["gc_to_hd"] == ft.load_map()
    assert len(ft.load_map()) == 154


@needs_game
def test_every_gc_message_with_mapped_tags_round_trips(scan):
    tags = scan.tags
    checked = 0
    for unit in scan.base_units:
        hd_text, missing = ft.gc_to_hd(unit.text, tags)
        if missing:
            continue
        back, back_missing = ft.hd_to_gc(hd_text, tags)
        assert back == unit.text and not back_missing, unit.uid
        checked += 1
    assert checked >= 4300


@needs_game
def test_unedited_hd_files_are_written_back_byte_for_byte():
    for path in sorted(HD_MSG.glob("*.msbt")):
        raw = path.read_bytes()
        msbt = Msbt(raw)
        texts = [to_editor(tokens) for tokens in msbt.messages]
        assert GameRules._save_msbt(Msbt(raw), texts) == raw, path.name


@needs_game
def test_subset_keeps_labels_attributes_and_messages():
    path = max(HD_MSG.glob("*.msbt"), key=lambda p: len(Msbt(p.read_bytes()).messages))
    raw = path.read_bytes()
    original = Msbt(raw)
    subset = Msbt(original.subset(list(range(len(original.messages))), original.messages))
    assert subset.messages == original.messages
    assert subset.labels == original.labels
    assert subset.section(b"ATR1") == original.section(b"ATR1")
    assert subset.section(b"TSY1") == original.section(b"TSY1")
    picked = Msbt(original.subset([1], [original.messages[1]]))
    assert picked.messages == [original.messages[1]]
    assert picked.labels == {0: original.labels[1]}


@needs_game
def test_project_builds_twice_with_the_planned_counts(tmp_path):
    first = command_project(_config(), tmp_path)
    blocks = len(json.loads((tmp_path / "picoripi" / "project.uiproj").read_text(encoding="utf-8"))["blocks"])
    second = command_project(_config(), tmp_path)
    assert first == second == {"Shared": 3432, "HD only": 1608}
    assert len(json.loads((tmp_path / "picoripi" / "project.uiproj").read_text(encoding="utf-8"))["blocks"]) == blocks


def _config(separate=()):
    return {
        "sources": [str(GC_MSG), str(HD_MSG)],
        "store": "family_translations.json",
        "gc_translation": "gc_translation",
        "separate": list(separate),
        "family_project": {"name": "test", "dir": "picoripi", "source": "picoripi_source",
                           "translation": "picoripi_translation"},
    }


def _shared_pair(scan):
    """A tagged linked message: (hd uid, gc unit)."""
    for hd_uid, (_p, gc_uid) in scan.links.items():
        if "{escape:" in scan.unit(gc_uid).text:
            return hd_uid, scan.unit(gc_uid)
    raise AssertionError("no tagged linked message")


@needs_game
def test_an_edit_in_the_gamecube_text_reaches_the_shared_folder_with_hd_tags(scan, tmp_path):
    config = _config()
    command_project(config, tmp_path)
    hd_uid, gc_unit = _shared_pair(scan)
    edited = gc_unit.text + " UA TEST"
    fam._write_gc_archives(scan, tmp_path / "gc_translation", {gc_unit.uid: edited}, always=True)
    store, _warnings, counts = fam.sync(fam.scan_family([str(GC_MSG), str(HD_MSG)], str(tmp_path / "picoripi")), tmp_path, config)
    assert counts["to_hd"] == 1 and counts["from_hd"] == 0
    assert fam._shared_texts(scan, tmp_path / "picoripi_translation")[hd_uid] == ft.gc_to_hd(edited, scan.tags)[0]
    out = tmp_path / "hd_out"
    fam.write_hd_output(scan, store, tmp_path / "picoripi_translation", out)
    name, index = hd_uid.rsplit("#", 1)
    assert "UA TEST" in to_editor(Msbt((out / name).read_bytes()).messages[int(index)])


@needs_game
def test_an_edit_in_the_shared_folder_reaches_the_gamecube_translation(scan, tmp_path):
    config = _config()
    command_project(config, tmp_path)
    hd_uid, gc_unit = _shared_pair(scan)
    shared = tmp_path / "picoripi_translation" / "Shared" / hd_uid.rsplit("#", 1)[0]
    units = [u for u in fam.hd_folder_units(scan, "Shared") if u.where == shared.name]
    msbt = Msbt(shared.read_bytes())
    texts = [to_editor(tokens) for tokens in msbt.messages]
    position = [u.uid for u in units].index(hd_uid)
    texts[position] += " UA TEST"
    shared.write_bytes(msbt.build([from_editor(t) for t in texts]))
    scan2 = fam.scan_family([str(GC_MSG), str(HD_MSG)], str(tmp_path / "picoripi"))
    _store, _warnings, counts = fam.sync(scan2, tmp_path, config)
    assert counts["from_hd"] == 1
    assert fam.read_base_translations(scan2, tmp_path / "gc_translation")[gc_unit.uid] == ft.hd_to_gc(texts[position], scan.tags)[0]
    again = fam.sync(scan2, tmp_path, config)[2]
    assert again == {"from_hd": 0, "to_hd": 0, "conflicts": 0}


@needs_game
def test_a_separate_message_is_not_linked(scan):
    from collections import Counter

    keys = Counter(u.key for u in scan.hd_units)
    hd_uid = next(u.uid for u in scan.hd_units if u.uid in scan.links and keys[u.key] == 1)
    other = fam.scan_family([str(GC_MSG), str(HD_MSG)], None, [hd_uid])
    assert hd_uid not in other.links and hd_uid in {u.uid for u in other.hd_only()}
    assert len(other.hd_only()) == len(scan.hd_only()) + 1


@needs_game
def test_pull_keeps_an_hd_override_while_its_hd_source_is_unchanged(scan, tmp_path):
    from core.family_projects.align import key_hash

    hd_uid = next(iter(scan.links))
    key = dict(scan.engine.units["hd"])[hd_uid]
    old = {"version": 2, "base": "gc", "texts": {"hd": {hd_uid: {"source": key_hash(key), "text": "own HD wording"}}}}
    store, _warnings = fam.pull(scan, old, tmp_path)
    assert store["texts"]["hd"][hd_uid]["text"] == "own HD wording"
    old["texts"]["hd"][hd_uid]["source"] = "stale"
    assert "hd" not in fam.pull(scan, old, tmp_path)[0]["texts"]


@needs_game
def test_an_hd_message_without_colour_stays_without_colour(scan, tmp_path):
    coloured = [u for u in scan.base_units if any(ft._is_colour(t) for t in from_editor(ft.gc_to_hd(u.text, scan.tags)[0]))]
    pair = next((hd, gc) for hd, (_m, gc) in scan.links.items()
                if gc in {u.uid for u in coloured}
                and not any(ft._is_colour(t) for t in Msbt((HD_MSG / hd.rsplit("#", 1)[0]).read_bytes()).messages[int(hd.rsplit("#", 1)[1])]))
    hd_uid, gc_uid = pair
    from core.family_projects.align import key_hash

    gc_unit = scan.unit(gc_uid)
    store = {"version": 2, "base": "gc",
             "texts": {"gc": {gc_uid: {"source": key_hash(gc_unit.key), "text": gc_unit.text}}}}
    fam.write_hd_output(scan, store, tmp_path / "translation", tmp_path / "out")
    name, index = hd_uid.rsplit("#", 1)
    tokens = Msbt((tmp_path / "out" / name).read_bytes()).messages[int(index)]
    assert not any(ft._is_colour(t) for t in tokens)


def test_family_file_is_found_for_the_gamecube_and_the_hd_project(tmp_path):
    (tmp_path / "GC" / "picoripi").mkdir(parents=True)
    (tmp_path / "GC" / "source" / "files" / "res" / "Msg").mkdir(parents=True)
    (tmp_path / "_family" / "picoripi").mkdir(parents=True)
    (tmp_path / "other" / "picoripi").mkdir(parents=True)
    path = tmp_path / "_family" / "family.json"
    path.write_text(json.dumps({"sources": ["../GC/source/files/res/Msg"], "gc_translation": "../GC/translation", "gc_project": "../GC/picoripi",
                                "family_project": {"dir": "picoripi"}}), encoding="utf-8")
    assert fam.family_file_for(str(tmp_path / "GC" / "picoripi")) == path
    assert fam.family_file_for(str(tmp_path / "_family" / "picoripi")) == path
    assert fam.family_file_for(str(tmp_path / "other" / "picoripi")) is None
    assert fam.sync_after_save(str(tmp_path / "other" / "picoripi")) is None
