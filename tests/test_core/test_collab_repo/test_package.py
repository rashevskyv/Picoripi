"""The access package: round trip, leaks, hostile archives, stale package, size limits, cancel."""
import json
import os
import subprocess
import zipfile
from pathlib import Path

import pytest

from core.collab.repo import package, store
from core.collab.repo.rows import Cancelled, RepoError
from core.glossary import series
from core.project_manager import ProjectManager
from core.project_models import Project

SECRET = "SENTINEL-API-KEY-9f3a"
ABSOLUTE = "Z:\\sentinel\\private\\folder"
FINGERPRINT = "f" * 64
COLLAB = {"project": {"id": "p1", "name": "Wind Waker HD", "plugin": "zelda_tww"}, "source_fingerprint": FINGERPRINT,
          "revision": 3, "repos": {"translation": "", "patch_gc": "", "patch_hd": ""}}
BASE = store.Base(3, {"Shared/message.msbt": {"message": ["Привіт", None]}})


class Owner:
    """A small fake project on disk: texts, a font folder, a texture, a glossary and the settings that hold secrets."""

    def __init__(self, root: Path):
        self.dir = root / "owner"
        self.source, self.translation = self.dir / "src", self.dir / "tr"
        for folder, text in ((self.source, "orig"), (self.translation, "trans")):
            (folder / "Shared").mkdir(parents=True)
            (folder / "Shared" / "message.msbt").write_text(text, encoding="utf-8")
        (self.dir / "fontfiles").mkdir()
        (self.dir / "fontfiles" / "a.bfn").write_bytes(b"font")
        (self.dir / "font_maps").mkdir()
        (self.dir / "font_maps" / "m.json").write_text("{}", encoding="utf-8")
        (self.dir / "textures" / "png").mkdir(parents=True)
        (self.dir / "textures" / "png" / "t.png").write_bytes(b"png")
        (self.dir / "textures" / "status.json").write_text("{}", encoding="utf-8")
        (self.dir / "glossary.json").write_text('[{"original": "Link"}]', encoding="utf-8")
        (self.dir / "project_settings.json").write_text(json.dumps({
            "translation_config": {"provider": "x", "api_key": SECRET}, "external_tools": [{"cmd": SECRET}],
            "original_file_path": ABSOLUTE + "\\o", "reference_patch_path": ABSOLUTE, "lines_per_page": 5,
            "block_names": {"0": "message"}, "fonts_dir_path": str(self.dir / "fontfiles"),
            "default_font_file": "../evil.bfn", "tag_css": "color: red", "mempalace_hierarchy_project_path": ABSOLUTE,
            "default_tag_mappings": {"<a>": "b"},
            "string_metadata": {"(0, 1)": {"font_file": "a.bfn", "width": 300, "keep_original": True},
                                "(0, 2)": {"font_file": "../x.bfn"}, "junk": {"width": 1}},
        }), encoding="utf-8")
        self.project = Project(name="Wind Waker HD", plugin_name="zelda_tww")
        self.project.metadata.update({"source_path": str(self.source), "translation_path": str(self.translation),
                                      "is_directory_mode": True,
                                      "settings": {"external_tools": [{"cmd": SECRET}], "bookmarks": [ABSOLUTE],
                                                   "newline_css": "bold"}})

    def export(self, target: Path, **kwargs) -> Path:
        return package.export_package(target, self.project, self.dir, COLLAB, BASE, **kwargs)

    def names(self, target: Path, **kwargs) -> set:
        with zipfile.ZipFile(self.export(target, **kwargs)) as z:
            return set(z.namelist())


def repo_with_collab(root: Path, fingerprint: str = FINGERPRINT) -> Path:
    repo = root / "repo"
    store.write_collab(repo, {**COLLAB, "source_fingerprint": fingerprint})
    return repo


def raw_archive(path: Path, names=("source/a.txt",), manifest=None, settings=None) -> Path:
    """A valid package plus ``names``; tests change one thing so a refusal has one possible reason."""
    base = {"format": 2, "project": {"name": "n", "plugin": "zelda_tww"}, "source_fingerprint": FINGERPRINT,
            "revision": 1}
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("manifest.json", json.dumps({**base, **(manifest or {})}))
        z.writestr("settings.json", json.dumps({"format": 2, **(settings or {})}))
        z.writestr("base.json", json.dumps({"format": 2, "revision": 1, "files": {}}))
        for name in names:
            z.writestr(name, "x")
    return path


def do_import(tmp_path, zip_path, name="t"):
    return package.import_package(zip_path, tmp_path / name, repo_with_collab(tmp_path), "olena")


def refused(tmp_path, zip_path, match, name="t"):
    with pytest.raises(RepoError, match=match):
        do_import(tmp_path, zip_path, name)
    assert not (tmp_path / name).exists()


# ------------------------------------------------------------------ round trip

def test_round_trip(tmp_path):
    owner = Owner(tmp_path)
    zip_path = owner.export(tmp_path / "out" / "pkg.zip")
    names = set(zipfile.ZipFile(zip_path).namelist())
    assert {"manifest.json", "settings.json", "base.json", "source/Shared/message.msbt",
            "translation/Shared/message.msbt", "fonts/dir/a.bfn", "fonts/font_maps/m.json",
            "textures/status.json", "glossary/glossary.json"} <= names
    assert not any(n.startswith("textures/png") or "project_settings" in n or n.endswith(".uiproj") for n in names)

    member = tmp_path / "member"
    result = package.import_package(zip_path, member, repo_with_collab(tmp_path), "olena")
    assert (member / "source" / "Shared" / "message.msbt").read_text(encoding="utf-8") == "orig"
    assert (member / "translation" / "Shared" / "message.msbt").read_text(encoding="utf-8") == "trans"
    assert (member / "fonts" / "dir" / "a.bfn").read_bytes() == b"font"
    assert (member / "font_maps" / "m.json").is_file() and (member / "glossary.json").is_file()

    pm = ProjectManager(result.project_file)
    assert pm.project.plugin_name == "zelda_tww" and pm.project.name == "Wind Waker HD"
    assert pm.project.metadata["source_path"] == str(member / "source")
    assert pm.project.metadata["translation_path"] == str(member / "translation")
    assert pm.project.metadata["is_directory_mode"] is True
    settings = json.loads((member / "project_settings.json").read_text(encoding="utf-8"))
    assert settings["lines_per_page"] == 5 and settings["block_names"] == {"0": "message"}
    assert settings["fonts_dir_path"] == str(member / "fonts" / "dir")
    assert "default_font_file" not in settings                      # a path, not a file name
    assert "default_tag_mappings" not in settings                   # saving it would write the plugin's aliases.json
    assert pm.project.metadata["settings"]["newline_css"] == "bold"
    assert store.read_config(member) == {"repo": str(tmp_path / "repo"), "login": "olena"}
    base = store.read_base(member)
    assert base.revision == 3 and base.files == BASE.files and result.revision == 3


def test_string_metadata_keeps_only_check_overrides(tmp_path):
    zip_path = Owner(tmp_path).export(tmp_path / "pkg.zip")
    member = tmp_path / "m"
    package.import_package(zip_path, member, repo_with_collab(tmp_path), "olena")
    settings = json.loads((member / "project_settings.json").read_text(encoding="utf-8"))
    assert settings["string_metadata"] == {"(0, 1)": {"font_file": "a.bfn", "width": 300}}


def test_single_file_project(tmp_path):
    owner = Owner(tmp_path)
    one_src, one_tr = tmp_path / "game.json", tmp_path / "game_tr.json"
    one_src.write_text("[]", encoding="utf-8")
    one_tr.write_text("[1]", encoding="utf-8")
    owner.project.metadata.update({"source_path": str(one_src), "translation_path": str(one_tr),
                                   "is_directory_mode": False})
    member = tmp_path / "m"
    result = package.import_package(owner.export(tmp_path / "p.zip"), member, repo_with_collab(tmp_path), "olena")
    meta = ProjectManager(result.project_file).project.metadata
    assert meta["is_directory_mode"] is False
    assert meta["source_path"] == str(member / "source" / "game.json")
    assert meta["translation_path"] == str(member / "translation" / "game_tr.json")


# ------------------------------------------------------------------ leaks (export)

def test_leak(tmp_path):
    owner = Owner(tmp_path)
    zip_path = owner.export(tmp_path / "pkg.zip")
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            raw = z.read(info)
            assert SECRET.encode() not in raw and b"sentinel" not in raw.lower().replace(SECRET.lower().encode(), b""), info.filename
            assert ABSOLUTE.encode() not in raw and ABSOLUTE.replace("\\", "\\\\").encode() not in raw, info.filename
        assert str(owner.dir).replace("\\", "\\\\").encode() not in z.read("settings.json")
    member = tmp_path / "member"
    package.import_package(zip_path, member, repo_with_collab(tmp_path), "olena")
    for file in (p for p in member.rglob("*") if p.is_file()):
        raw = file.read_bytes()
        assert SECRET.encode() not in raw and ABSOLUTE.encode() not in raw, file


@pytest.mark.parametrize("folder", ["translation", "source", "fonts"])
def test_walked_folder_holding_the_project_folder_is_refused(tmp_path, folder):
    owner = Owner(tmp_path)
    if folder == "fonts":                                               # a parent of the project folder
        settings_file = owner.dir / "project_settings.json"
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        settings_file.write_text(json.dumps({**settings, "fonts_dir_path": str(owner.dir.parent)}), encoding="utf-8")
    else:
        owner.project.metadata[f"{folder}_path"] = str(owner.dir)       # the project folder itself
    out = tmp_path / "out"
    with pytest.raises(RepoError, match="project folder"):
        owner.export(out / "pkg.zip")
    assert not out.exists() or list(out.iterdir()) == []


def test_secret_and_local_files_are_skipped_by_name_everywhere(tmp_path):
    owner = Owner(tmp_path)
    shelf = owner.source / "Shared"
    local = ["project_settings.json", "x.uiproj", "x.bak", "x.json.bak_20261207", ".picoripi_session",
             ".picoripi_session.clean", "issues_cache.json", ".hidden"]
    for name in local:
        (shelf / name).write_text(SECRET, encoding="utf-8")
    (shelf / "collab").mkdir()
    (shelf / "collab" / "config.json").write_text(SECRET, encoding="utf-8")
    (shelf / ".git").mkdir()
    (shelf / ".git" / "config").write_text(SECRET, encoding="utf-8")
    names = owner.names(tmp_path / "p.zip")
    assert "source/Shared/message.msbt" in names
    assert not [n for n in names if n.startswith("source/Shared/") and n != "source/Shared/message.msbt"]


def test_a_killed_copy_leaves_no_part_file_in_the_package(tmp_path):
    owner = Owner(tmp_path)
    (owner.source / "Shared" / "message.msbt.k3x9ab_q.part").write_text("half", encoding="utf-8")
    (owner.translation / "Shared" / "fontres.arc.p0q8zz_1.part").write_text("half", encoding="utf-8")
    names = owner.names(tmp_path / "p.zip")
    assert "source/Shared/message.msbt" in names and not [n for n in names if n.endswith(".part")]


def test_export_refuses_a_package_no_member_could_import(tmp_path, monkeypatch):
    owner = Owner(tmp_path)
    monkeypatch.setattr(package, "MAX_ENTRIES", 5)         # three JSON parts plus two files is the limit
    with pytest.raises(RepoError, match="too large for members"):
        owner.export(tmp_path / "many.zip")
    assert not (tmp_path / "many.zip").exists()
    monkeypatch.setattr(package, "MAX_ENTRIES", 200_000)
    monkeypatch.setattr(package, "MAX_BYTES", 10)
    with pytest.raises(RepoError, match="too large for members"):
        owner.export(tmp_path / "big.zip")
    assert not list(tmp_path.glob("*.zip*"))
    monkeypatch.setattr(package, "MAX_BYTES", 4 * 1024 ** 3)
    assert owner.export(tmp_path / "ok.zip").is_file()


def _junction(link: Path, target: Path) -> None:
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
def test_junctions_are_not_followed(tmp_path):
    owner = Owner(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text(SECRET, encoding="utf-8")
    inner, root = owner.source / "Shared" / "link", tmp_path / "rootlink"
    _junction(inner, outside)
    _junction(root, outside)
    try:
        assert not [n for n in owner.names(tmp_path / "p.zip") if "private" in n or "link" in n]
        owner.project.metadata["translation_path"] = str(root)
        with pytest.raises(RepoError, match="link"):
            owner.export(tmp_path / "q.zip")
    finally:
        for link in (inner, root):
            os.rmdir(link)                  # the junction itself, never through it
    assert (outside / "private.txt").is_file()


def test_glossary_is_the_newest_one_the_app_picks(tmp_path):
    owner = Owner(tmp_path)
    (owner.dir / "glossary.md").write_text("# newer", encoding="utf-8")
    os.utime(owner.dir / "glossary.json", (1, 1))
    assert {n for n in owner.names(tmp_path / "p.zip") if n.startswith("glossary/")} == {"glossary/glossary.md"}


# ------------------------------------------------------------------ settings

def test_settings_are_type_checked_and_path_free():
    ok = {"tag_bold": True, "lines_per_page": 4, "tag_css": "color: red", "block_names": {"0": "a"},
          "autofix_enabled": {"X": False}, "spellchecker_language": None}
    assert package.allowed_settings({**ok, "api_key": "k", "default_tag_mappings": {"a": "b"}}) == ok
    wrong = {"tag_bold": "yes", "lines_per_page": "5", "autofix_enabled": {"X": "no"}, "game_dialog_max_width_pixels": True,
             "tag_css": 5, "default_font_file": "a/b.bfn", "context_menu_tags": {"single_tags": [5]}}
    assert package.allowed_settings(wrong) == {}


@pytest.mark.parametrize("value", ["C:\\x\\y", "see c:/x", "\\\\server\\share", "a//b", "file:x", "go %APPDATA% now",
                                   "cost $HOME", "${HOME}", "/etc/passwd", "~/x"])
def test_path_like_and_expandable_values_are_dropped(value):
    assert package.allowed_settings({"tag_css": value, "newline_css": "ok"}) == {"newline_css": "ok"}
    assert package.allowed_settings({"context_menu_tags": {"single_tags": [[value]], "wrap_tags": []}}) == {}
    assert package.allowed_settings({"autofix_enabled": {value: True}}) == {}


def test_block_names_that_cannot_be_shared_refuse():
    with pytest.raises(RepoError, match="block names"):
        package.allowed_settings({"block_names": {"0": "C:/x"}})


def test_import_filters_settings_too(tmp_path):
    zip_path = raw_archive(tmp_path / "p.zip", settings={
        "translation_config": {"api_key": SECRET}, "default_tag_mappings": {"a": "b"}, "lines_per_page": "5",
        "tag_css": "a $B", "tag_bold": True, "default_font_file": "..\\x.bfn", "fonts_dir_path": ABSOLUTE,
        "string_metadata": {"(1, 2)": {"width": 40, "keep_original": True}}})
    result = do_import(tmp_path, zip_path)
    settings = json.loads((result.project_dir / "project_settings.json").read_text(encoding="utf-8"))
    assert settings == {"tag_bold": True, "string_metadata": {"(1, 2)": {"width": 40}}}


# ------------------------------------------------------------------ hostile archives

def test_clean_raw_archive_imports(tmp_path):
    result = do_import(tmp_path, raw_archive(tmp_path / "ok.zip"))
    assert (result.project_dir / "source" / "a.txt").is_file()


@pytest.mark.parametrize("name", ["../evil.txt", "/abs.txt", "C:/x", "C:\\x", "source/../../evil", "unknown/file.txt",
                                  "source", "manifest.json/x", "source//x", "source/con.txt", "source/NUL",
                                  "source/Aux.dat", "source/COM¹.txt", "source/lpt²", "source/a.", "source/a ", "source/a:b", "glossary/series/x.json",
                                  "textures/../../x"])
def test_hostile_names_are_refused(tmp_path, name):
    refused(tmp_path, raw_archive(tmp_path / "bad.zip", ["source/a.txt", name]), "not allowed")
    assert not (tmp_path / "evil.txt").exists() and not (tmp_path.parent / "evil.txt").exists()


def test_duplicate_names_after_case_folding_are_refused(tmp_path):
    refused(tmp_path, raw_archive(tmp_path / "bad.zip", ["source/a.txt", "source/A.TXT"]), "not allowed")


def test_symlink_entry_is_refused(tmp_path):
    zip_path = raw_archive(tmp_path / "bad.zip")
    with zipfile.ZipFile(zip_path, "a") as z:
        info = zipfile.ZipInfo("source/link")
        info.external_attr = 0o120777 << 16
        z.writestr(info, "../../x")
    refused(tmp_path, zip_path, "not allowed")


def test_wrong_format_and_missing_manifest(tmp_path):
    refused(tmp_path, raw_archive(tmp_path / "w.zip", manifest={"format": 1}), "another format", "t1")
    none = tmp_path / "n.zip"
    with zipfile.ZipFile(none, "w") as z:
        z.writestr("source/a.txt", "x")
        z.writestr("base.json", "{}")
    refused(tmp_path, none, "no manifest.json", "t2")
    refused(tmp_path, tmp_path / "missing.zip", "cannot be opened", "t3")


@pytest.mark.parametrize("manifest", [
    {"project": {"name": "n", "plugin": "../zelda_tww"}}, {"project": {"name": "n", "plugin": "no_such_plugin_x"}},
    {"project": {"name": "n", "plugin": "a b"}}, {"project": {"name": "n", "plugin": 5}},
    {"project": {"name": "", "plugin": "zelda_tww"}}, {"project": {"name": "n" * 300, "plugin": "zelda_tww"}},
    {"project": {"name": ["n"], "plugin": "zelda_tww"}}, {"revision": -1}, {"revision": True}, {"revision": "3"},
    {"revision": 10 ** 12}])
def test_manifest_is_validated(tmp_path, manifest):
    refused(tmp_path, raw_archive(tmp_path / "bad.zip", manifest=manifest), "damaged|plugin")


def test_stale_package_is_refused(tmp_path):
    zip_path = Owner(tmp_path).export(tmp_path / "pkg.zip")
    with pytest.raises(RepoError, match="out of date"):
        package.import_package(zip_path, tmp_path / "t", repo_with_collab(tmp_path, "0" * 64), "olena")
    assert not (tmp_path / "t").exists()


def test_target_must_be_empty(tmp_path):
    zip_path = Owner(tmp_path).export(tmp_path / "pkg.zip")
    target = tmp_path / "t"
    target.mkdir()
    (target / "mine.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(RepoError, match="not empty"):
        package.import_package(zip_path, target, repo_with_collab(tmp_path), "olena")
    assert [p.name for p in target.iterdir()] == ["mine.txt"]


def test_too_many_entries_and_too_many_bytes_are_refused(tmp_path, monkeypatch):
    zip_path = raw_archive(tmp_path / "p.zip", ["source/a.txt", "source/b.txt", "source/c.txt"])
    monkeypatch.setattr(package, "MAX_ENTRIES", 5)
    refused(tmp_path, zip_path, "too large", "t1")
    monkeypatch.setattr(package, "MAX_ENTRIES", 200_000)
    monkeypatch.setattr(package, "MAX_BYTES", 3)
    refused(tmp_path, zip_path, "too large", "t2")


def test_empty_source_is_refused_in_folder_mode(tmp_path):
    refused(tmp_path, raw_archive(tmp_path / "p.zip", ["translation/a.txt"]), "no source files")


# ------------------------------------------------------------------ cancel

def test_export_cancel_leaves_nothing(tmp_path):
    owner = Owner(tmp_path)
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 2

    out = tmp_path / "out"
    with pytest.raises(Cancelled):
        owner.export(out / "pkg.zip", cancelled=cancelled)
    assert list(out.iterdir()) == []


def test_import_cancel_leaves_nothing(tmp_path):
    zip_path = Owner(tmp_path).export(tmp_path / "pkg.zip")
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 3

    new, empty = tmp_path / "new", tmp_path / "empty"
    empty.mkdir()
    for target in (new, empty):
        with pytest.raises(Cancelled):
            package.import_package(zip_path, target, repo_with_collab(tmp_path), "olena", cancelled)
        calls.clear()
    assert not new.exists() and list(empty.iterdir()) == []


# ------------------------------------------------------------------ series glossary

def test_series_glossaries_travel_and_resolve_inside_the_member_project(tmp_path):
    owner = Owner(tmp_path)
    folder_level = tmp_path / "_glossary"                            # found above the project folder
    folder_level.mkdir()
    (folder_level / "glossary.json").write_text('[{"original": "Folder"}]', encoding="utf-8")
    (folder_level / "pending_changes.json").write_text('{"changes": []}', encoding="utf-8")
    linked = tmp_path / "links" / "series.json"
    linked.parent.mkdir()
    linked.write_text('[{"original": "Linked"}]', encoding="utf-8")
    series.set_series_links(owner.project, [linked])
    owner_chain = series.series_chain(owner.project, owner.dir)
    assert owner_chain == [linked, folder_level / "glossary.json"]

    names = owner.names(tmp_path / "p.zip")
    assert {"glossary/series/0.json", "glossary/series/1.json"} <= names
    assert not [n for n in names if "pending" in n]

    member = tmp_path / "member"
    result = package.import_package(tmp_path / "p.zip", member, repo_with_collab(tmp_path), "olena")
    project = ProjectManager(result.project_file).project
    chain = series.series_chain(project, member)
    assert len(chain) == 2 and all(Path(p).resolve().is_relative_to(member.resolve()) for p in chain)
    assert [p.read_bytes() for p in chain] == [p.read_bytes() for p in owner_chain]
    assert not (tmp_path / "member" / "_glossary").exists()


# ------------------------------------------------------------------ final review

def test_a_walk_root_inside_local_state_is_refused_and_a_hidden_root_is_skipped(tmp_path):
    owner = Owner(tmp_path)
    (owner.dir / "collab").mkdir()
    (owner.dir / "collab" / "config.json").write_text(SECRET, encoding="utf-8")
    settings_file = owner.dir / "project_settings.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    settings_file.write_text(json.dumps({**settings, "fonts_dir_path": str(owner.dir / "collab")}), encoding="utf-8")
    with pytest.raises(RepoError, match="local state"):
        owner.export(tmp_path / "a.zip")
    hidden = tmp_path / ".hidden_fonts"
    hidden.mkdir()
    (hidden / "x.bfn").write_bytes(b"x")
    settings_file.write_text(json.dumps({**settings, "fonts_dir_path": str(hidden)}), encoding="utf-8")
    assert not [n for n in owner.names(tmp_path / "b.zip") if n.startswith("fonts/dir")]


def test_a_package_json_is_capped_by_what_is_read_not_by_its_header(tmp_path, monkeypatch):
    zip_path = raw_archive(tmp_path / "p.zip")
    monkeypatch.setattr(store, "MAX_INBOX_BYTES", 20)
    refused(tmp_path, zip_path, "too large")


def test_a_deeply_nested_json_is_refused_not_crashed(tmp_path):
    zip_path = tmp_path / "deep.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("manifest.json", "[" * 200_000)
    refused(tmp_path, zip_path, "cannot be read")
