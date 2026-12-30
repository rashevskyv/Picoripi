"""Re-wrap the finished translations of a project and list what does not fit (``core/reflow.py``).

``python -m mcp_server.reflow <project.uiproj> [--also <other.uiproj>] [--report <file.html>] [--json <file>]
[--write]``. Without ``--write`` nothing is changed. With it, the project's files are backed up first and the
editor's own save writes the strings; close Picoripi before. ``--also`` names another edition with the same words
whose windows the new lines must fit too.
"""
from __future__ import annotations

import argparse
import collections
import html
import json
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from core.reflow import Box, reflow_text
from core.tag_utils import ANY_TAG_PATTERN_STR
from core.translation.layout_class import layout_class_for
from core.translation.layout_contract import editor_text_for_layout, resolve_lines_per_window
from mcp_server import translate
from plugins.base_game_rules import BaseGameRules
from utils.width import font_map_for_string, measure_width, resolve_width_limits

_TAG = re.compile(ANY_TAG_PATTERN_STR)
_TRANSLATED = re.compile("[А-Яа-яІіЇїЄєҐґ]")
_UNFIT_LIMIT = 0.05    # a larger share of originals wider than their window means wrong widths, not a wrong game
# A width that many strings share is real only if one original line in ten comes this close to it: a default or a
# guess that is too wide would join lines that overflow in the game.
_PROVEN_STRINGS, _PROVEN_SHARE = 100, 0.75
_LISTS = ("changes", "needs_rewording", "too_wide_typed")    # the long parts of a result


def _words_key(text: str) -> str:
    return " ".join(_TAG.sub("", text).split()).casefold()


def _empty_lines(text: str) -> int:
    return sum(not line.strip() for line in text.split("\n"))


class _Project:
    """One open project: each string as the editor lays it out, and the window it must fit."""

    def __init__(self, project: str) -> None:
        self.window, _ = translate.open_project(Path(project))
        self.rules = self.window.current_game_rules
        self.data = self.window.data_store.data

    def strings(self):
        """``(block, string, stored translation)`` of every translated string."""
        current = self.window.data_processor.get_current_string_text
        for b, block in enumerate(self.data):
            for s in range(len(block)):
                text = current(b, s)[0]
                if text and _TRANSLATED.search(text):
                    yield b, s, str(text)

    def canonical(self, stored: str) -> str:
        """The editor's lines with the game's own tag codes (aliases undone), which the plugin rules read."""
        return self.rules.replace_aliases_with_tags(editor_text_for_layout(stored, self.rules))

    def font(self, b: int, s: int) -> Dict[str, Any]:
        """The editor's width table for this string."""
        window = self.window
        meta = (getattr(window, "string_metadata", None) or {}).get((b, s), {})
        return font_map_for_string(window.all_font_maps, window.font_map, meta, self.rules, b, s)

    def box(self, b: int, s: int, measure_as: Callable[[str], str]) -> Box:
        window = self.window
        meta = (getattr(window, "string_metadata", None) or {}).get((b, s), {})
        font = self.font(b, s)
        warn, maximum = resolve_width_limits(meta, self.rules, b, s, window.line_width_warning_threshold_pixels,
                                             window.game_dialog_max_width_pixels)
        icons, mappings = window.icon_sequences, window.default_tag_mappings
        return Box(lambda line: measure_width(self.rules, measure_as(line), font, icons, mappings), warn, maximum)

    def fits(self, box: Box, text: str) -> bool:
        return all(box.measure(line.rstrip()) <= box.max for line in text.split("\n"))

    def block_name(self, b: int) -> str:
        return str(self.window.data_store.block_names.get(str(b), b))

    def files(self) -> List[Path]:
        """What a save of this project can rewrite: the translation files of its blocks and the session."""
        manager = self.window.project_manager
        found = []
        for block in manager.project.blocks:
            meta = block.metadata or {}
            if meta.get("is_archive_member"):
                found.append(Path(manager.project.metadata.get("translation_path", "")) / meta["archive_rel_path"])
            else:
                found.append(Path(manager.get_absolute_path(block.translation_file, is_translation=True)))
        found += [Path(manager.project_dir) / name for name in (".picoripi_session", ".picoripi_session.json")]
        return [path for path in dict.fromkeys(found) if path.is_file()]


def _companion_boxes(companions: Sequence[_Project], measure_as_names: Callable[[str], str]) -> Dict[str, List[Box]]:
    """Words of a message -> the boxes of the same words in the other editions (only widths their original fits)."""
    boxes: Dict[str, List[Box]] = collections.defaultdict(list)
    for other in companions:
        for b, s, text in other.strings():
            box = other.box(b, s, measure_as_names)
            if other.fits(box, other.canonical(str(other.data[b][s]))):
                boxes[_words_key(other.canonical(text))].append(box)
    return boxes


def _gui_running() -> bool:
    """A Picoripi main window is open: it would not see the change and would overwrite it on its next save."""
    if sys.platform != "win32":
        return False    # ponytail: window titles are read on Windows only; elsewhere the caller closes Picoripi
    import ctypes

    titles: List[str] = []
    user32 = ctypes.windll.user32

    def collect(hwnd, _):
        buffer = ctypes.create_unicode_buffer(256)
        if user32.IsWindowVisible(ctypes.c_void_p(hwnd)) and user32.GetWindowTextW(ctypes.c_void_p(hwnd), buffer, 256):
            titles.append(buffer.value)
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(collect), 0)
    return any(re.match(r"Picoripi v\d", title) for title in titles)


def _backup(projects: Sequence[_Project]) -> Path:
    folder = Path(projects[0].window.project_manager.project_dir) / "reflow_backup" / time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True)
    manifest = {}
    files = dict.fromkeys(path for project in projects for path in project.files())
    for number, path in enumerate(files):
        name = f"{number:03d}_{path.name}"
        shutil.copy2(path, folder / name)
        manifest[name] = str(path)
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return folder


def reflow_project(project: str, write: bool = False, also: Sequence[str] = ()) -> Dict[str, Any]:
    """Check every finished translation of ``project`` and re-break the lines that need it."""
    main = _Project(project)
    rules = main.rules
    described = type(rules).get_reflow_rules is not BaseGameRules.get_reflow_rules
    if not described and type(rules).fit_text_to_window is not BaseGameRules.fit_text_to_window:
        return {"project": project, "error": f"{main.window.active_game_plugin} wraps text its own way and does "
                                             "not describe its windows to the re-wrap (get_reflow_rules)"}
    paths = [*rules.get_reflow_companions(main.window.project_manager.project_dir), *also]
    companions = [_Project(path) for path in paths]
    skipped: collections.Counter = collections.Counter()
    kept: collections.Counter = collections.Counter()
    changes: List[Dict[str, Any]] = []
    rewording: List[Dict[str, Any]] = []
    typed_wide: List[Dict[str, Any]] = []
    shared: Optional[Dict[str, List[Box]]] = None
    reach: Dict[int, List[float]] = collections.defaultdict(list)    # width -> how close each original comes to it
    checked = measured = 0
    for b, s, stored in main.strings():
        checked += 1
        # A table with letters, but not all of this text's, measures by guesses: such lines are neither moved nor
        # judged. A table without any letter (no font of the game at all) is left to the window widths set by hand.
        font = main.font(b, s)
        if any(len(c) == 1 and c.isalpha() for c in font) and any(
                c.isalpha() and c not in font for c in re.sub(ANY_TAG_PATTERN_STR, "", main.canonical(stored))):
            skipped["the font width table lacks letters of the text"] += 1
            continue
        source = str(main.data[b][s])
        found = rules.get_reflow_rules(b, s)
        # A plugin that describes its windows decides; else the editor's guess from the original's lines does.
        if found is None or (not described and layout_class_for(main.window, b, s, source) == "lines"):
            skipped["the window shows lines as typed"] += 1
            # Its lines stay, but one wider than the window is still reported.
            box = main.box(b, s, lambda line: line)
            text = main.canonical(stored)
            if not main.fits(box, text) and main.fits(box, main.canonical(source)):
                typed_wide.append({"block": b, "string": s, "name": main.block_name(b), "text": text})
            continue
        text, english = main.canonical(stored), main.canonical(source)
        if rules.convert_editor_text_to_data(text) != stored:
            skipped["the editor form does not give the stored text back"] += 1
            continue
        measure_as = found.get("measure_as") or (lambda line: line)
        box = main.box(b, s, measure_as)
        measured += 1
        if not main.fits(box, english):
            skipped["the original does not fit the width set for this window"] += 1
            continue
        reach[box.max].append(max(box.measure(line.rstrip()) for line in english.split("\n")) / box.max)
        if shared is None:
            shared = _companion_boxes(companions, measure_as)
        boxes = [box, *shared.get(_words_key(text), [])]
        new, pages = reflow_text(text, english, resolve_lines_per_window(main.window, b, s), boxes, found)
        where = {"block": b, "string": s, "name": main.block_name(b), "width": box.max}
        kept.update(page["kept"] for page in pages if "kept" in page)
        wide = [page for page in pages if "too_wide" in page]
        if wide:
            rewording.append({**where, "text": new, "over": max(page["too_wide"] for page in wide)})
        data = rules.convert_editor_text_to_data(new)
        # Only spaces, line breaks and the tag every line opens with may differ (compared as laid out: a stored
        # break can be the text "\n").
        prefix = found.get("line_prefix") or r"(?!)"
        if data != stored and "".join(re.sub(prefix, "", new).split()) == "".join(re.sub(prefix, "", text).split()):
            # A window that no plugin describes may have no pages: the padding of a page would be a real gap.
            if not described and _empty_lines(new) > _empty_lines(text):
                skipped["a shorter page would add an empty line"] += 1
                continue
            why = sorted({reason for page in pages for reason in page.get("why", [])})
            changes.append({**where, "old": stored, "new": data, "why": why, "boxes": len(boxes)})
    loose = {width: len(found) for width, found in reach.items()
             if len(found) >= _PROVEN_STRINGS and sorted(found)[len(found) * 9 // 10] < _PROVEN_SHARE}
    if loose:
        changes = [item for item in changes if item["width"] not in loose]
        rewording = [item for item in rewording if item["width"] not in loose]
        skipped["the originals do not come near the width set for this window"] += sum(loose.values())
    result = {"project": project, "also": paths, "checked": checked, "changed": len(changes),
              "skipped_strings": dict(skipped), "kept_pages": dict(kept), "needs_rewording": rewording,
              "too_wide_typed": typed_wide, "changes": changes, "written": 0, "unconfirmed_widths": loose}
    unfit = skipped["the original does not fit the width set for this window"]
    if not checked:
        result["warning"] = "no translated string was read: check the project's translation folder"
    elif unfit > measured * _UNFIT_LIMIT:
        result["warning"] = (f"{unfit} of {measured} originals do not fit the widths set for this project: "
                             "set the widths first, the changes are not to be trusted")
        if write:
            return {**result, "error": "nothing was written: " + result["warning"]}
    if write and changes:
        if _gui_running():
            return {**result, "error": "Picoripi is open: close it and run again (nothing was written)"}
        result["backup"] = str(_backup([main, *companions]))
        items = [{"block": c["block"], "string": c["string"], "text": c["new"], "old": c["old"]} for c in changes]
        result.update(translate.write_translations(project, items))
    return result


def report_html(result: Dict[str, Any]) -> str:
    """The changes and the strings that need other words, side by side."""
    def cell(text: str) -> str:
        return f"<td><pre>{html.escape(text)}</pre></td>"

    def where(item: Dict[str, Any], note: str) -> str:
        return (f"<td>{html.escape(item['name'])} #{item['string']}<br>"
                f"<small>{html.escape(note)}</small></td>")

    wide = "".join(f"<tr>{where(i, str(i['over']) + ' px over')}{cell(i['text'])}</tr>"
                   for i in result.get("needs_rewording", []))
    changed = "".join(f"<tr>{where(i, ', '.join(i['why']))}{cell(i['old'])}{cell(i['new'])}</tr>"
                      for i in result.get("changes", []))
    typed = "".join(f"<tr>{where(i, '')}{cell(i['text'])}</tr>" for i in result.get("too_wide_typed", []))
    summary = {key: value for key, value in result.items() if key not in _LISTS}
    return ("<!doctype html><meta charset='utf-8'><title>Re-wrap report</title><style>body{font:14px sans-serif}"
            "td{border:1px solid #999;padding:4px;vertical-align:top}pre{margin:0;white-space:pre-wrap}</style>"
            f"<pre>{html.escape(json.dumps(summary, ensure_ascii=False, indent=1))}</pre>"
            f"<h2>Needs other words</h2><table>{wide}</table><h2>Too wide, lines shown as typed</h2><table>{typed}"
            f"</table><h2>New line breaks</h2><table>{changed}</table>")


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m mcp_server.reflow", description=__doc__.splitlines()[0])
    parser.add_argument("project")
    parser.add_argument("--also", action="append", default=[])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--report")
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    result = reflow_project(args.project, args.write, args.also)
    if args.report:
        Path(args.report).write_text(report_html(result), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    summary = {key: value for key, value in result.items() if key not in _LISTS}
    summary.update({key: len(result.get(key, [])) for key in _LISTS[1:]})
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
