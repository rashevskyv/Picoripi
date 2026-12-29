"""Wind Waker family plan: GameCube (BMG in ``bmgres*.arc``) and Wind Waker HD (68 MSBT files).

The GameCube folder is the base. A message of HD links to a GameCube message when both have the same family match
key: the editor text with tags read in one syntax and colour removed (``family_tags.match_key``). Units with equal
keys pair in order; a key that repeats gets a count suffix, so the engine's order alignment pairs them exactly.

The HD project has two folders of MSBT subset files: "Shared" (HD messages with a GameCube partner, shown in HD tags)
and "HD only" (the rest, plus the messages the family file lists under ``separate``). The shared text is the
GameCube translation; ``sync`` copies an edit of either side to the other. The HD output is written by
``write_hd_output``: each message takes its family text (converted to HD tags) or its own subset text.

Sources are recognised by content: GameCube by its 4426 BMG messages, HD by its 68 MSBT files and 5040 messages.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional, Sequence, Tuple

from core.containers.rarc_container import RarcContainer
from core.family_projects.model import FamilyMember, FamilyPlan
from core.family_projects.align import key_hash
from core.family_projects.store import Family as EngineFamily, fanout, links
from plugins.common.msbt import Msbt
from utils.atomic_io import atomic_write_bytes
from utils.logging_utils import log_warning

from . import family_tags as ft
from .tags import from_editor, to_editor

GC_ARCHIVE_GLOB = "bmgres*.arc"
HD_FILE_GLOB = "*.msbt"
HD_ONLY_FOLDER = "HD only"
SHARED_FOLDER = "Shared"
STATE_FILE = "sync_state.json"
GC_FINGERPRINT = {"messages": 4426, "zel_00.bmg": 4411}
HD_FINGERPRINT = {"files": 68, "messages": 5040}
BASE, HD = "gc", "hd"
KEY_SEPARATOR = "\x1f"


@dataclass(frozen=True)
class Unit:
    """One message of a version. uid: stable id (archive or file, member, index). text: editor text of the version."""

    uid: str
    member_key: str
    where: str         # archive name (GameCube) or MSBT file name (HD)
    inner: str         # BMG path inside the archive, "" for HD
    index: int
    text: str
    key: str           # family match key (unique: count suffix added)


def make_rules(project_dir: Optional[Path]):
    """The GameCube rules, reading the character map of project_dir (the same path the app takes)."""
    from plugins.zelda_tww.rules import GameRules

    if project_dir is None:
        return GameRules()
    window = SimpleNamespace(project_manager=SimpleNamespace(project_dir=str(project_dir)))
    return GameRules(main_window_ref=window)


def gc_archives(folder: Path) -> List[Path]:
    return sorted(folder.glob(GC_ARCHIVE_GLOB))


def hd_files(folder: Path) -> List[Path]:
    return sorted(folder.glob(HD_FILE_GLOB))


def _gc_editor_texts(archive: Path, rules) -> List[Tuple[str, str, int, str]]:
    """(archive, inner path, index, editor text) of every BMG message of one archive."""
    container = RarcContainer(archive.read_bytes())
    out = []
    for path in container.list_files():
        if not path.endswith(".bmg"):
            continue
        data, _names = rules.load_data_from_json_obj(container.read_file(path))
        for index, text in enumerate(data[0] if data else []):
            out.append((archive.name, path, index, text))
    return out


def _hd_editor_texts(path: Path) -> List[Tuple[str, str, int, str]]:
    msbt = Msbt(path.read_bytes())
    return [(path.name, "", index, to_editor(tokens)) for index, tokens in enumerate(msbt.messages)]


def recognise(gc_count: Optional[Dict[str, int]], hd_count: Optional[Dict[str, int]]) -> Optional[str]:
    """BASE, HD, or None. Counts: GameCube message total and its zel_00 count; HD file and message totals."""
    if gc_count and gc_count.get("messages") == GC_FINGERPRINT["messages"] \
            and gc_count.get("zel_00.bmg") == GC_FINGERPRINT["zel_00.bmg"]:
        return BASE
    if hd_count and hd_count.get("files") == HD_FINGERPRINT["files"] \
            and hd_count.get("messages") == HD_FINGERPRINT["messages"]:
        return HD
    return None


class FamilyScan:
    """The scanned family: the base units, the HD units and their links. Built by ``scan_family``."""

    def __init__(self, base_folder: Path, hd_folder: Path, project_dir: Optional[Path] = None,
                 separate: Sequence[str] = ()):
        self.base_folder = base_folder
        self.hd_folder = hd_folder
        self.rules = make_rules(project_dir)
        self.tags = ft.TagMap(ft.load_map())
        self.separate = frozenset(separate)
        base_rows = [row for archive in gc_archives(base_folder) for row in _gc_editor_texts(archive, self.rules)]
        hd_rows = [row for path in hd_files(hd_folder) for row in _hd_editor_texts(path)]
        self.base_units = self._units(BASE, base_rows, "gc")
        self.hd_units = self._units(HD, hd_rows, "hd")
        self.engine = EngineFamily(
            base=BASE,
            parents={BASE: (), HD: (BASE,)},
            units={BASE: [(u.uid, u.key) for u in self.base_units], HD: [(u.uid, u.key) for u in self.hd_units]},
            exact_keys=True,
        )
        self.links = links(self.engine)[HD]          # hd uid -> (gc, gc uid)
        self._by_uid = {u.uid: u for u in self.base_units + self.hd_units}

    def _units(self, member: str, rows, side: str) -> List[Unit]:
        units = []
        for where, inner, index, text in rows:
            uid = f"{where}/{inner}#{index}" if inner else f"{where}#{index}"
            key = ft.match_key(text, side, self.tags)
            if uid in self.separate:
                key += f"{KEY_SEPARATOR}own"   # worded differently on purpose: never linked to the GameCube message
            units.append(Unit(uid, member, where, inner, index, text, key))
        return units

    def read(self, member: str) -> List[Tuple[str, str]]:
        """(uid, key) per unit, in file order."""
        units = self.base_units if member == BASE else self.hd_units
        return [(u.uid, u.key) for u in units]

    def unit(self, uid: str) -> Unit:
        return self._by_uid[uid]

    def hd_only(self) -> List[Unit]:
        return [u for u in self.hd_units if u.uid not in self.links]

    def plan(self) -> FamilyPlan:
        members = (
            FamilyMember(BASE, "GameCube", str(self.base_folder), base=True),
            FamilyMember(HD, "HD", str(self.hd_folder), parents=(BASE,)),
        )
        return FamilyPlan(members=members, read=self.read)


def scan_family(sources: Sequence[str], project_dir: Optional[str] = None, separate: Sequence[str] = ()) -> FamilyScan:
    """Recognise the two source folders by content and scan them. Raises ValueError when they do not fit.

    separate: HD message ids (``file.msbt#index``) that stay HD-only although a GameCube message has the same text."""
    rules = make_rules(Path(project_dir) if project_dir else None)
    found: Dict[str, Path] = {}
    for text in sources:
        folder = Path(text)
        gc_count = None
        if gc_archives(folder):
            rows = [row for archive in gc_archives(folder) for row in _gc_editor_texts(archive, rules)]
            gc_count = {"messages": len(rows), "zel_00.bmg": sum(1 for r in rows if r[1] == "zel_00.bmg")}
        hd_count = None
        if hd_files(folder):
            rows = [row for path in hd_files(folder) for row in _hd_editor_texts(path)]
            hd_count = {"files": len(hd_files(folder)), "messages": len(rows)}
        kind = recognise(gc_count, hd_count)
        if kind is None:
            raise ValueError(f"not a Wind Waker message folder: {folder}")
        if kind in found:
            raise ValueError(f"two sources are the same version: {found[kind]} and {folder}")
        found[kind] = folder
    if BASE not in found or HD not in found:
        raise ValueError("the Wind Waker family needs the GameCube and the HD message folders")
    return FamilyScan(found[BASE], found[HD], Path(project_dir) if project_dir else None, separate)


def plan_for_sources(sources: Sequence[str], project_dir: Optional[str] = None) -> FamilyPlan:
    return scan_family(sources, project_dir).plan()


# -- writing ----------------------------------------------------------------------------------------

def hd_folder_units(family: FamilyScan, folder: str) -> List[Unit]:
    """The HD messages of one project folder, in file order: "Shared" (linked to a GameCube message) or "HD only"."""
    return [u for u in family.hd_units if (u.uid in family.links) == (folder == SHARED_FOLDER)]


def hd_subset(family: FamilyScan, folder: str, source: Path, out: Path, texts: Optional[Dict[str, str]] = None) -> int:
    """Write out/<file>.msbt with the messages of one HD file that belong to ``folder``. texts: uid -> editor text
    to write instead of the original. Returns the messages written (0: no file)."""
    units = [u for u in hd_folder_units(family, folder) if u.where == source.name]
    if not units:
        return 0
    msbt = Msbt(source.read_bytes())
    messages = [from_editor(texts[u.uid]) if texts and u.uid in texts else msbt.messages[u.index] for u in units]
    atomic_write_bytes(out, msbt.subset([u.index for u in units], messages))
    return len(units)


def build_sources(family: FamilyScan, root: Path) -> Dict[str, int]:
    """The HD project's source root: the HD messages as "Shared" and "HD only" subsets. Returns messages per folder."""
    root.mkdir(parents=True, exist_ok=True)
    counts = {SHARED_FOLDER: 0, HD_ONLY_FOLDER: 0}
    for folder in counts:
        for path in hd_files(family.hd_folder):
            counts[folder] += hd_subset(family, folder, path, root / folder / path.name)
    return counts


def _write_gc_archives(family: FamilyScan, out: Path, texts: Dict[str, str], always: bool = False) -> int:
    """Write the GameCube archives with the changed messages. Returns the BMG files rewritten."""
    out.mkdir(parents=True, exist_ok=True)
    changed_files = 0
    for archive in gc_archives(family.base_folder):
        container = RarcContainer(archive.read_bytes())
        changed_any = False
        for path in container.list_files():
            if not path.endswith(".bmg"):
                continue
            blob = container.read_file(path)
            family.rules.load_data_from_json_obj(blob)
            current = family.rules.load_data_from_json_obj(blob)[0][0]
            new = [texts.get(f"{archive.name}/{path}#{i}", text) for i, text in enumerate(current)]
            if new == current:
                continue
            container.write_file(path, family.rules.save_data_to_json_obj([new], {}))
            changed_any = True
            changed_files += 1
        if changed_any or always:
            atomic_write_bytes(out / archive.name, container.pack())
    return changed_files


def push_base(family: FamilyScan, store: dict, translation_root: Path) -> Tuple[int, List[str]]:
    """Write the shared (GameCube) translations into the translation root. Returns (BMG files, warnings)."""
    out, warnings = fanout(family.engine, store, BASE)
    changed = {uid: text for uid, text in out.items() if text is not None}
    return _write_gc_archives(family, translation_root, changed, always=True), warnings


def hd_tokens(uid: str, text: str) -> list:
    """HD tokens of an editor text. A GameCube ``{escape:..}`` code left in it would be printed on screen: refuse."""
    tokens = from_editor(text)
    leaked = [m.group(0) for t in tokens if isinstance(t, str) for m in ft.GC_ESCAPE.finditer(t)]
    if leaked:
        raise ValueError(f"{uid}: GameCube codes would be shown as text in the HD game: {' '.join(leaked)}")
    return tokens


def write_hd_output(family: FamilyScan, store: dict, translation_root: Path, out: Path) -> Tuple[int, List[str]]:
    """Write every HD MSBT file for the game: linked messages from the family text (HD tags), HD-only messages from
    the project's "HD only" subset. Unchanged files are written as they are. Returns (files written, warnings)."""
    fam_out, warnings = fanout(family.engine, store, HD)
    own: Dict[str, str] = {}
    subset_root = translation_root / HD_ONLY_FOLDER
    for path in hd_files(family.hd_folder):
        subset = subset_root / path.name
        if not subset.is_file():
            continue
        subset_msbt = Msbt(subset.read_bytes())
        for position, unit in enumerate([u for u in family.hd_only() if u.where == path.name]):
            own[unit.uid] = to_editor(subset_msbt.messages[position])
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for path in hd_files(family.hd_folder):
        msbt = Msbt(path.read_bytes())
        new_tokens = []
        changed = False
        for index, tokens in enumerate(msbt.messages):
            uid = f"{path.name}#{index}"
            text = None
            if uid in family.links:
                gc_text = fam_out.get(uid)
                text = ft.gc_to_hd(gc_text, family.tags)[0] if gc_text is not None else None
                if text is not None and not any(ft._is_colour(token) for token in tokens):
                    # the HD original has no colour here: keep it so, whatever colour the GameCube text has
                    text = to_editor([token for token in from_editor(text) if not ft._is_colour(token)])
            elif uid in own:
                text = own[uid]
            if text is None or text == to_editor(tokens):
                new_tokens.append(tokens)
                continue
            new_tokens.append(hd_tokens(uid, text))
            changed = True
        if changed:
            atomic_write_bytes(out / path.name, msbt.build(new_tokens))
        else:
            atomic_write_bytes(out / path.name, path.read_bytes())
        written += 1
    return written, warnings


def count_units(family: FamilyScan) -> Dict[str, int]:
    """Messages per family folder: the base (GameCube archives) and HD only."""
    return {"base": len(family.base_units), "HD only": len(family.hd_only()),
            "linked": len(family.links)}


def _shared_texts(family: FamilyScan, translation_root: Path) -> Dict[str, str]:
    """HD message id -> editor text, read from the "Shared" subset files of the HD project's translation root."""
    texts: Dict[str, str] = {}
    for path in hd_files(family.hd_folder):
        units = [u for u in hd_folder_units(family, SHARED_FOLDER) if u.where == path.name]
        copy = translation_root / SHARED_FOLDER / path.name
        if units and copy.is_file():
            texts.update({u.uid: to_editor(tokens) for u, tokens in zip(units, Msbt(copy.read_bytes()).messages)})
    return texts


def sync(family: FamilyScan, root: Path, config: dict) -> Tuple[dict, List[str], Dict[str, int]]:
    """Bring the GameCube translation and the HD project's "Shared" folder to one text per linked message.

    The shared text lives in the GameCube translation archives (``gc_translation``). The HD project shows it in HD tags
    in the "Shared" subset files. ``sync_state.json`` keeps what each side held at the last sync, so a side that
    changed since then wins; when both changed, the GameCube text wins. Returns (store, warnings, counts).
    """
    from core.family_projects.align import key_hash
    from core.family_projects.store import save_store
    import json

    translation_root = root / config["family_project"]["translation"]
    gc_root = (root / config["gc_translation"]).resolve()
    state_path = root / STATE_FILE
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    store, warnings = pull(family, _load_store_for(root, config), gc_root)
    gc_texts = store["texts"].setdefault(BASE, {})
    shared = _shared_texts(family, translation_root)
    keys = dict(family.engine.units[BASE])
    counts = {"from_hd": 0, "to_hd": 0, "conflicts": 0}
    wanted: Dict[str, str] = {}
    for hd_uid, (_parent, gc_uid) in family.links.items():
        gc_text = gc_texts.get(gc_uid, {}).get("text", "")
        seen, own = state.get(hd_uid), shared.get(hd_uid)
        if seen is not None and own is not None and own != seen["hd"]:       # edited in the HD project
            if gc_text != seen["gc"]:
                counts["conflicts"] += 1
                warnings.append(f"{hd_uid}: edited on both sides since the last sync; the GameCube text is kept")
            else:
                new_text, missing = ft.hd_to_gc(own, family.tags)
                if missing:
                    warnings.append(f"{hd_uid}: unmapped tags {missing}; the HD edit is not shared")
                elif new_text != gc_text:
                    gc_texts[gc_uid] = {"source": key_hash(keys[gc_uid]), "text": new_text}
                    gc_text = new_text
                    counts["from_hd"] += 1
        wanted[hd_uid] = ft.gc_to_hd(gc_text, family.tags)[0] if gc_text else family.unit(hd_uid).text
        state[hd_uid] = {"gc": gc_text, "hd": wanted[hd_uid]}
    if counts["from_hd"]:
        push_base(family, store, gc_root)
    for path in hd_files(family.hd_folder):
        names = [u.uid for u in hd_folder_units(family, SHARED_FOLDER) if u.where == path.name]
        changed = [uid for uid in names if shared.get(uid) != wanted[uid]]
        if changed:
            counts["to_hd"] += len(changed)
            hd_subset(family, SHARED_FOLDER, path, translation_root / SHARED_FOLDER / path.name, wanted)
    save_store(root / config.get("store", "family_translations.json"), store)
    from utils.atomic_io import atomic_write_json
    atomic_write_json(state_path, state, ensure_ascii=False)
    return store, warnings, counts


# -- project and command line ----------------------------------------------------------------------

PROJECT_PLUGIN = "zelda_tww"


def _copy_missing_subsets(family: FamilyScan, source_root: Path, translation_root: Path) -> int:
    """The translation copy of each HD-only subset: the source copy until the translator edits it."""
    copied = 0
    for folder in (SHARED_FOLDER, HD_ONLY_FOLDER):
        for path in sorted((source_root / folder).glob("*.msbt")) if (source_root / folder).is_dir() else []:
            target = translation_root / folder / path.name
            if not target.exists():
                atomic_write_bytes(target, path.read_bytes())
                copied += 1
    return copied


_SESSION_FILES = (".picoripi_session", ".picoripi_session.json", ".picoripi_session.clean")


def _forget_session(project_dir: Path) -> Optional[str]:
    """The sync rewrote translation files of this project behind its saved session, which would show, and later
    save, the old text. The session is moved aside, so the next open reads the files. A session with unsaved edits
    stays; the returned warning says so."""
    import json
    import os
    import pickle

    paths = [project_dir / name for name in _SESSION_FILES if (project_dir / name).is_file()]
    try:
        snapshots = [json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json" else pickle.loads(p.read_bytes())
                     for p in paths if p.suffix != ".clean"]    # the editor's own files
        if any(s.get("edited_data") or s.get("unsaved_changes") for s in snapshots):
            return f"{project_dir}: the saved session has unsaved edits and keeps the old Shared text"
    except Exception as error:    # an unreadable session is left for the editor to judge
        return f"{project_dir}: the saved session was not read ({error}) and may hold old Shared text"
    for path in paths:
        os.replace(path, path.with_name(path.name + ".before_sync.bak"))
    return None


def run_sync(config: dict, root: Path) -> Tuple[Dict[str, int], int, List[str]]:
    """``sync`` and the HD output. Returns (counts, HD files written, warnings)."""
    fam = config["family_project"]
    sources = [str((root / entry).resolve()) for entry in config["sources"]]
    family = scan_family(sources, str(root / fam["dir"]), config.get("separate", ()))
    store, warnings, counts = sync(family, root, config)
    for direction, folder in (("to_hd", fam["dir"]), ("from_hd", config.get("gc_project"))):
        if counts[direction] and folder:
            note = _forget_session(root / folder)
            if note:
                log_warning(note, category="file_ops")
                warnings.append(note)
    written, hd_warnings = write_hd_output(family, store, root / fam["translation"],
                                           root / config.get("hd_output", "family_out/hd/Message"))
    return counts, written, warnings + hd_warnings


def family_file_for(project_dir: str) -> Optional[Path]:
    """The ``family.json`` whose GameCube or HD project is ``project_dir``, or None."""
    import json
    import os

    folder = Path(project_dir)
    for candidate in (folder.parent / "family.json", folder.parent.parent / "_family" / "family.json"):
        if not candidate.is_file():
            continue
        config = json.loads(candidate.read_text(encoding="utf-8"))
        if "gc_project" not in config:
            continue
        root = candidate.parent
        projects = [root / config["family_project"]["dir"], root / config["gc_project"]]
        if any(p.is_dir() and os.path.samefile(p, folder) for p in projects):
            return candidate
    return None


def family_config(project_dir: str) -> Optional[Tuple[Path, dict]]:
    """``(family.json path, its content)`` when ``project_dir`` is the family (HD) project itself, else None."""
    import json
    import os

    if not project_dir:
        return None
    path = family_file_for(project_dir)
    if path is None:
        return None
    config = json.loads(path.read_text(encoding="utf-8"))
    own = path.parent / config["family_project"]["dir"]
    return (path, config) if own.is_dir() and os.path.samefile(own, project_dir) else None


def asset_search_roots(project_dir: str) -> List[Tuple[str, Optional[str]]]:
    """Where the game's own files of a family project lie: the GameCube tree (``files`` and ``sys`` folders) and the
    Wii U tree (``Font``, ``Layout``, ``Pack``, ``Message``), each with its sibling translation tree when present.
    Found from the message folders in ``family.json``; only folders that exist."""
    found = family_config(project_dir)
    if found is None:
        return []
    path, config = found
    roots: List[Tuple[str, Optional[str]]] = []
    sources = [(path.parent / entry).resolve() for entry in config.get("sources", ())]
    gc_translation = (path.parent / config["gc_translation"]).resolve() if config.get("gc_translation") else None
    gc_folders = [f for f in sources if gc_archives(f)]           # by content, as scan_family does: the order is free
    hd_folders = [f for f in sources if f not in gc_folders and hd_files(f)]
    for folder in gc_folders[:1]:                                 # the GameCube messages: .../source/files/res/Msg
        top = next((p for p in (folder, *folder.parents) if (p / "files").is_dir()), None)
        if top is not None:
            tail = folder.relative_to(top).parts
            translated = None                                     # the same tail under the translation folder
            if gc_translation is not None and gc_translation.parts[len(gc_translation.parts) - len(tail):] == tail:
                translated = gc_translation.parents[len(tail) - 1] if tail else gc_translation
            roots.append((str(top), str(translated) if translated is not None and translated.is_dir() else None))
    for folder in hd_folders[:1]:                                 # the Wii U messages: .../source/Message
        top = folder.parent
        translated = top.parent / "translation"
        if top.is_dir():
            roots.append((str(top), str(translated) if translated.is_dir() else None))
    return roots


def sync_after_save(project_dir: str) -> Optional[Dict[str, int]]:
    """After the GameCube or the HD project saved: copy the edit to the other one. None: not a family project."""
    import json

    path = family_file_for(project_dir)
    if path is None:
        return None
    return run_sync(json.loads(path.read_text(encoding="utf-8")), path.parent)[0]


def command_project(config: dict, root: Path) -> Dict[str, int]:
    """Build the source roots, the translation roots and the HD .uiproj. Returns the messages per folder."""
    from plugins.zelda_bmg.family_project import create_project

    fam = config["family_project"]
    project_dir, source_root, translation_root = root / fam["dir"], root / fam["source"], root / fam["translation"]
    sources = [str((root / entry).resolve()) for entry in config["sources"]]
    family = scan_family(sources, str(project_dir) if project_dir.exists() else None, config.get("separate", ()))
    build_sources(family, source_root)
    _copy_missing_subsets(family, source_root, translation_root)
    sync(family, root, config)
    rules = make_rules(project_dir)
    carry = root / fam["carry_from"] if fam.get("carry_from") else None
    # create_project carries the translation map and the settings of the GameCube project (no message metadata).
    create_project(project_dir, source_root, translation_root, fam.get("name", "Wind Waker family"), rules,
                   carry_from=carry, plugin_name=PROJECT_PLUGIN)
    return count_project(project_dir, rules)


def count_project(project_dir: Path, rules) -> Dict[str, int]:
    """Messages per top-level folder of the project, read through the project (the base archives sit in the ".extracted" folder)."""
    from plugins.zelda_bmg.family_project import count_messages

    return count_messages(project_dir, rules)


def _load_store_for(root: Path, config: dict) -> dict:
    from core.family_projects.store import load_store

    return load_store(root / config.get("store", "family_translations.json"), BASE)


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["plan", "project", "sync", "verify"])
    parser.add_argument("family", type=Path, help="path to the family file (json)")
    args = parser.parse_args(argv)
    config_path = args.family.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    root = config_path.parent
    sources = [str((root / entry).resolve()) for entry in config["sources"]]
    if args.command == "plan":
        family = scan_family(sources)
        print("plan:", count_units(family))
        return 0
    if args.command == "project":
        print("project folders:", command_project(config, root))
        return 0
    fam = config["family_project"]
    project_dir, translation_root = root / fam["dir"], root / fam["translation"]
    if args.command == "sync":
        counts, written, warnings = run_sync(config, root)
        print(f"sync: {counts['from_hd']} HD edits to GameCube, {counts['to_hd']} texts to the HD project, "
              f"{counts['conflicts']} conflicts, {written} HD MSBT files")
        for line in warnings:
            print("  warning:", line)
        return 0
    family = scan_family(sources, str(project_dir), config.get("separate", ()))
    print("plan:", count_units(family))
    print("project:", count_project(project_dir, make_rules(project_dir)))
    shared, texts = _shared_texts(family, translation_root), {u.uid: u.text for u in family.hd_units}
    print("shared messages that differ from the original HD text:", sum(1 for k, v in shared.items() if v != texts[k]))
    return 0



def read_base_translations(family: FamilyScan, translation_root: Path) -> Dict[str, str]:
    """Translated text per GameCube unit id, read back from the translation root archives. Untranslated: no entry."""
    translated: Dict[str, str] = {}
    for archive in gc_archives(family.base_folder):
        copy = translation_root / archive.name
        if not copy.is_file():
            continue
        for where, inner, index, text in _gc_editor_texts(copy, family.rules):
            uid = f"{where}/{inner}#{index}"
            source = family.unit(uid).text
            if text != source:
                translated[uid] = text
    return translated


def pull(family: FamilyScan, store: dict, translation_root: Path) -> Tuple[dict, List[str]]:
    """The store rebuilt from the translator's shared (GameCube) edits. Returns (store, warnings).

    An HD text of the old store that differs from its GameCube partner (an HD override) stays while its HD source
    is unchanged: no editor shows it, so a rebuild must not drop it.
    """
    from core.family_projects.store import seed

    translations = {BASE: read_base_translations(family, translation_root)}
    fresh, warnings = seed(family.engine, translations)
    for uid, entry in store.get("texts", {}).get(HD, {}).items():
        if uid in family.links and entry["source"] == key_hash(dict(family.engine.units[HD])[uid]):
            fresh["texts"].setdefault(HD, {})[uid] = entry
    return fresh, warnings


if __name__ == "__main__":
    import sys

    sys.exit(main())
