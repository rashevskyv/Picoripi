"""The owner's project and a member's imported copy give the same row keys and the same source fingerprint."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.collab.repo import package, store
from core.collab.repo.rows import block_names_of, build_index
from core.containers import ContainerManager
from core.project_manager import ProjectManager
from .test_package import BASE, COLLAB, FINGERPRINT


class _Archive:
    inner: list = []

    def list_files(self):
        return list(_Archive.inner)


def _window(manager, rows):
    """The parts of the main window the keys read; one data block per project block, in project order."""
    blocks = manager.project.blocks
    names = {Path(b.source_file).name: b for b in blocks}
    data = [list(rows[Path(b.source_file).name]) for b in blocks]
    assert set(names) == set(rows)
    return SimpleNamespace(data_store=SimpleNamespace(data=data, block_names={}),
                           project_manager=manager, block_to_project_file_map={i: i for i in range(len(blocks))}), data


def _fingerprint(manager, rows):
    window, data = _window(manager, rows)
    names = block_names_of(window)
    return names, build_index(names, data).fingerprint()


def _import(owner, tmp_path):
    zip_path = package.export_package(tmp_path / "pkg.zip", owner.project, owner.project_dir, COLLAB, BASE)
    repo = tmp_path / "repo"
    store.write_collab(repo, {**COLLAB, "source_fingerprint": FINGERPRINT})
    result = package.import_package(zip_path, tmp_path / "member", repo, "olena")
    member = ProjectManager(result.project_file)
    member.sync_project_files()                 # what opening the project does
    return member


@pytest.fixture
def fake_container(monkeypatch):
    monkeypatch.setattr(ContainerManager, "open", staticmethod(lambda raw: _Archive()))


def test_directory_mode_keys_and_fingerprint_survive_the_package(tmp_path):
    source, translation = tmp_path / "src", tmp_path / "tr"
    for folder in (source, translation):
        (folder / "msg").mkdir(parents=True)
        (folder / "msg" / "b.txt").write_text("b", encoding="utf-8")
    owner = ProjectManager()
    assert owner.create_new_project(tmp_path / "owner", "p", "zelda_bmg", source_path=str(source),
                                    translation_path=str(translation), is_directory_mode=True)
    owner.sync_project_files()
    for folder in (source, translation):                   # a file that came later: the owner's block list is longer
        (folder / "a.txt").write_text("a", encoding="utf-8")
    owner.sync_project_files()
    rows = {"a.txt": ["a1", "a2"], "b.txt": ["b1"]}

    member = _import(owner, tmp_path)

    mine, theirs = _fingerprint(owner, rows), _fingerprint(member, rows)
    assert sorted(mine[0]) == sorted(theirs[0]) == [("a.txt", "0000"), ("msg/b.txt", "0000")]
    assert mine[1] == theirs[1]


def test_file_mode_container_keys_and_fingerprint_survive_the_package(tmp_path, fake_container):
    source, translation = tmp_path / "My Game (copy).arc", tmp_path / "My Game (copy) tr.arc"
    source.write_bytes(b"one")
    translation.write_bytes(b"one")
    owner = ProjectManager()
    assert owner.create_new_project(tmp_path / "owner", "p", "zelda_bmg", source_path=str(source),
                                    translation_path=str(translation), is_directory_mode=False)
    _Archive.inner = ["b.bmg"]
    owner.sync_project_files()
    source.write_bytes(b"two, longer")                       # the game file grew: a new inner file is appended
    translation.write_bytes(b"two, longer")
    _Archive.inner = ["a.bmg", "b.bmg"]
    owner.sync_project_files()
    assert [Path(b.source_file).name for b in owner.project.blocks] == ["b.bmg", "a.bmg"]
    rows = {"a.bmg": ["a1", "a2"], "b.bmg": ["b1"]}

    member = _import(owner, tmp_path)

    assert [Path(b.source_file).name for b in member.project.blocks] == ["a.bmg", "b.bmg"]      # the container's order
    mine, theirs = _fingerprint(owner, rows), _fingerprint(member, rows)
    assert sorted(mine[0]) == sorted(theirs[0]) == [("a.bmg", "0000"), ("b.bmg", "0000")]
    assert mine[1] == theirs[1]
    assert not any("Game" in file for file, _block in mine[0] + theirs[0])
