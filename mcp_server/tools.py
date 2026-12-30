"""The tools of the MCP server as plain functions: no MCP types, no Qt, no window. Read only, except write_translations and import_font.

The server reads files on disk. Edits that sit unsaved in a running Picoripi window are not visible here.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.project_library import registry
from core.project_library.plugin_facts import default_load_rules
from utils.constants import SETTINGS_DIR
from utils.logging_utils import log_debug

ISSUES_CACHE_NAME = "issues_cache.json"


def list_projects(data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Every project in the Project Manager registry: path, id, platform, whether the file exists."""
    document = registry.read(data_dir or SETTINGS_DIR, set_aside=False)
    return [
        {
            "path": entry.get("path", ""),
            "id": entry.get("id", ""),
            "platform": entry.get("platform", ""),
            "exists": os.path.isfile(entry.get("path", "")),
        }
        for entry in document.get("projects", [])
    ]


def issue_rules(plugin: str) -> Dict[str, Dict[str, Any]]:
    """The problem definitions of a game plugin: id -> definition (name, description, severity as the plugin gives it)."""
    rules = default_load_rules(plugin)
    return {pid: dict(definition) for pid, definition in rules.get_problem_definitions().items()}


def _project_dir(project: str) -> Path:
    path = Path(project)
    return path.parent if path.suffix.lower() == ".uiproj" else path


def issue_summary(project: str, block: Optional[int] = None, problem: Optional[str] = None, limit: int = 200) -> Dict[str, Any]:
    """What the project's last issue scan found, read from ``issues_cache.json``. Never rescans, never writes.

    ``block`` and ``problem`` filter the listed items; the counts always cover the whole project.
    """
    cache_path = _project_dir(project) / ISSUES_CACHE_NAME
    if not cache_path.is_file():
        return {"source": "none", "reason": f"{ISSUES_CACHE_NAME} not found; open the project in Picoripi once", "path": str(cache_path)}
    with cache_path.open("r", encoding="utf-8") as handle:
        cache = json.load(handle)
    by_problem: Counter = Counter()
    by_block: Counter = Counter()
    items: List[Dict[str, Any]] = []
    for block_key, entries in (cache.get("problems") or {}).items():
        for string_idx, subline_idx, ids in entries:
            by_problem.update(ids)
            by_block[block_key] += len(ids)
            if block is not None and int(block_key) != block:
                continue
            for pid in ids:
                if problem is None or pid == problem:
                    items.append({"block": int(block_key), "string": string_idx, "subline": subline_idx, "problem": pid})
    return {
        "source": "cached",
        "cache_mtime": cache_path.stat().st_mtime,
        "plugin_id": (cache.get("settings") or {}).get("plugin_id"),
        "total": sum(by_problem.values()),
        "by_problem": dict(by_problem.most_common()),
        "by_block": dict(by_block.most_common()),
        "items": items[:limit],
        "truncated": len(items) > limit,
    }


class _ProjectHolder:
    """What plugin hooks read from the main window during a fit check: the project manager with the project loaded
    (without the load's one-time folder migration, which saves the ``.uiproj``), so a plugin finds a block's file;
    an empty data store (no text is loaded)."""

    def __init__(self, project: Path, document: Dict[str, Any]):
        from core.data_store import AppDataStore
        from core.project_manager import ProjectManager
        from core.project_models import Project

        self.data_store = AppDataStore()
        self.project_manager = ProjectManager()
        self.project_manager.project_dir, self.project_manager.project_file_path = str(project.parent), str(project)
        self.project_manager.project = Project.from_dict(document)


class _FitProject:
    """What a fit check needs from one project, read once: rules, settings, translation fonts, source BMGs."""

    def __init__(self, project: Path):
        from core.bfn_core import BfnCore
        from core.font_formats.sources import resolve
        from utils.constants import user_plugin_file_or_shipped

        document = json.loads(project.read_text(encoding="utf-8"))
        self.metadata = document.get("metadata") or {}
        self.blocks = document.get("blocks") or []
        self.plugin = document.get("plugin_name") or "default_plugin"
        self.rules = default_load_rules(self.plugin, _ProjectHolder(project, document))
        settings_path = project.parent / "project_settings.json"
        self.settings = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else {}
        # The editor reads the project's translation map first, then the plugin's (font_map_loader).
        map_path = project.parent / "translation_map.json"
        if not map_path.is_file():
            map_path = user_plugin_file_or_shipped(self.plugin, "translation_map.json")
        translation_map = json.loads(map_path.read_text(encoding="utf-8")) if map_path.is_file() else {}
        sources_path = user_plugin_file_or_shipped(self.plugin, "font_sources.json")
        descriptors = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.is_file() else []
        self.font_maps: Dict[str, Dict[str, Any]] = {}
        for source in resolve([d for d in descriptors if d.get("format") == "bfn"], self.metadata):
            try:
                font = BfnCore()
                font.load(source.read_current())
            except (OSError, ValueError, KeyError, IndexError) as error:
                log_debug(f"check_fit: font {source.label} skipped: {error}")
                continue
            self.font_maps.setdefault(Path(source.member or source.name).name, font.to_font_map(translation_map or None))
        self.editor = None
        if not self.font_maps:   # no GameCube font: the editor's own fonts and per-string windows
            from mcp_server.translate import open_project
            try:
                window = open_project(project)[0]
            except Exception as error:  # a project the editor cannot open is still checked for tags
                log_debug(f"check_fit: project not opened: {error}")
            else:
                if window.all_font_maps:   # ``window.font_map`` alone can be a generic table, not the game's
                    self.editor, self.rules = window, window.current_game_rules
        self._bmgs: Dict[int, Any] = {}

    def source_bmg(self, block: int):
        """The original BMG behind a block (archive member or file), parsed once; None when it cannot be read."""
        if block in self._bmgs:
            return self._bmgs[block]
        from core.containers.container_manager import ContainerManager
        from plugins.zelda_bmg.bmg_tool import BMGFile

        bmg = None
        meta = (self.blocks[block].get("metadata") or {}) if 0 <= block < len(self.blocks) else {}
        if meta.get("is_archive_member"):
            try:
                container = ContainerManager.open((Path(self.metadata.get("source_path", "")) / meta["archive_rel_path"]).read_bytes())
                bmg = BMGFile()
                bmg.load(container.read_file(meta["archive_file_name"]))
            except (OSError, ValueError, KeyError, AttributeError) as error:
                log_debug(f"check_fit: block {block} source not read: {error}")
                bmg = None
        self._bmgs[block] = bmg
        return bmg


_FIT_CACHE: Dict[str, _FitProject] = {}


def check_fit(project: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure translated strings as the editor does: width of every line in the translation font against the
    window of that message, line count against lines per page, the plugin's problem rules and the tag check.

    ``items``: ``[{"block": 0, "string": 12, "text": "..."}]``. Reads files only; the open window is not used.
    ``width_checked`` false means the pixel numbers are not real: no font of the game was found, or its width
    table has no entry for the letters listed in ``missing_letters``.
    """
    from core.tag_utils import ANY_TAG_PATTERN_STR
    from handlers.analyzer_context import analyzer_string_context
    from utils.width import calculate_string_width, font_map_for_string, measure_width, resolve_width_limits

    key = str(Path(project).resolve())
    fit = _FIT_CACHE.get(key)
    if fit is None:
        fit = _FIT_CACHE[key] = _FitProject(Path(project))
    rules = fit.rules
    analyzer = getattr(rules, "problem_analyzer", rules)
    definitions = rules.get_problem_definitions()
    default_warn = int(fit.settings.get("line_width_warning_threshold_pixels") or 280)
    default_max = int(fit.settings.get("game_dialog_max_width_pixels") or 300)
    default_lines = int(fit.settings.get("lines_per_page") or 0)
    first_font = next(iter(fit.font_maps.values()), {})
    window, metadata = fit.editor, {}
    if window:
        default_warn = window.line_width_warning_threshold_pixels
        default_max = window.game_dialog_max_width_pixels
        metadata = getattr(window, "string_metadata", None) or {}
    missing: set = set()    # letters the editor's width table does not hold: their width is a guess
    results = []
    for item in items:
        block, string, text = int(item["block"]), int(item["string"]), str(item.get("text", ""))
        bmg = fit.source_bmg(block)
        source = ""
        if bmg is not None:
            # The plugin reads message attributes from its last loaded BMG when it has no window (single-file mode).
            rules.last_loaded_bmg = bmg
            getattr(rules, "_bmg_block_resolve_cache", {}).pop(block, None)
            if 0 <= string < len(bmg.messages):
                source = rules.msg_to_editor_text(bmg.messages[string]) if hasattr(rules, "msg_to_editor_text") else ""
        layout = (rules.get_string_layout(block, string) if hasattr(rules, "get_string_layout") else None) or {}
        meta = metadata.get((block, string), {})
        warn, hard = resolve_width_limits(meta, rules, block, string, default_warn, default_max)
        if window:
            font_map = font_map_for_string(window.all_font_maps, window.font_map, meta, rules, block, string)
            plain = re.sub(ANY_TAG_PATTERN_STR, "", rules.replace_aliases_with_tags(text))
            missing.update(char for char in plain if char.isalpha() and char not in font_map)
        else:
            font_map = fit.font_maps.get(str(layout.get("font_file") or ""), first_font)
        lines = []
        with analyzer_string_context(analyzer, block, string):   # a plugin may measure in the font of this message
            # A game with window context measures the whole message at once (one number per line); else each line alone.
            whole = rules.line_widths(text, font_map) if hasattr(rules, "line_widths") else None
            for index, line in enumerate(text.split("\n")):
                if whole is not None and index < len(whole):
                    width = whole[index]
                elif window:
                    width = measure_width(rules, rules.replace_aliases_with_tags(line), font_map,
                                          window.icon_sequences, window.default_tag_mappings)
                else:
                    width = rules.calculate_string_width_override(line, font_map) if hasattr(rules, "calculate_string_width_override") else None
                if width is None:
                    width = calculate_string_width(line, font_map)
                lines.append({"text": line, "px": int(width), "over_warn": width > warn, "over_max": width > hard})
            sublines = analyzer.analyze_data_string(text, font_map, warn, hard) or []
        found = sorted({pid for subline in sublines for pid in subline})
        if source and analyzer.check_tags_mismatch(source, text) is True:
            found.append(getattr(analyzer.problem_ids, "PROBLEM_TAG_WARNING", "TAG_WARNING"))
        lines_per_page = int(layout.get("lines_per_page") or default_lines)
        results.append({
            "block": block, "string": string, "warn_width": warn, "max_width": hard, "lines_per_page": lines_per_page,
            "lines": lines, "ok": not found and not any(line["over_max"] for line in lines),
            "problems": [{"id": pid, "name": (definitions.get(pid) or {}).get("name", "")} for pid in found],
        })
    result = {"source": "fresh", "width_checked": bool(fit.font_maps or fit.editor) and not missing, "items": results}
    if missing:
        result["missing_letters"] = "".join(sorted(missing))
    return result


def scan_string(plugin: str, text: str, source_text: str = "", width_threshold: int = 280) -> Dict[str, Any]:
    """Check one translated string with the plugin's rules.

    Width is not measured: it needs the project's font map, which this server does not load. The tag check and
    the plugin rules that do not need a font run as in the editor.
    """
    rules = default_load_rules(plugin)
    analyzer = rules.problem_analyzer
    sublines = analyzer.analyze_data_string(text, {}, width_threshold, None) or []
    found = sorted({pid for subline in sublines for pid in subline})
    if source_text and analyzer.check_tags_mismatch(source_text, text) is True:
        found.append(getattr(analyzer.problem_ids, "PROBLEM_TAG_WARNING", "TAG_WARNING"))
    definitions = rules.get_problem_definitions()
    return {
        "source": "fresh",
        "width_checked": False,
        "problems": [{"id": pid, "definition": definitions.get(pid, {})} for pid in found],
    }


_MEMPALACE_CACHE: Dict[str, Any] = {}


def _mempalace(project_dir: Path):
    """One MemPalace client per project directory; None when the project has no database (none is created)."""
    key = str(project_dir.resolve())
    if key not in _MEMPALACE_CACHE:
        client = None
        if (project_dir / "mempalace_local.db").is_file():
            try:
                from core.mempalace.client import MemePalaceClient

                client = MemePalaceClient(str(project_dir))
            except Exception as error:  # a damaged database must not break the tool
                log_debug(f"string_context: MemPalace not opened: {error}")
        _MEMPALACE_CACHE[key] = client
    return _MEMPALACE_CACHE[key]


def _json_part(part: Any) -> Any:
    if isinstance(part, str):
        return part
    return {key: (value.hex() if isinstance(value, (bytes, bytearray)) else value) for key, value in dict(part).items()}


def string_context(project: str, block: int, string: int) -> Dict[str, Any]:
    """Everything known about one string for a translator: story path, speaker, source neighbours, saved translation.

    Reads files only. Each part that cannot be read is reported as ``none`` and does not fail the call.
    """
    project_dir = _project_dir(project)
    result: Dict[str, Any] = {"block": block, "string": string, "mempalace": "none", "structure": [], "speaker_name": None}
    client = _mempalace(project_dir)
    if client is not None:
        try:
            contexts = client.get_story_string_contexts(str(block), string)
            if contexts:
                first = contexts[0]
                result.update(mempalace="found", structure=list(first.structure_path), speaker_name=first.speaker_name)
        except Exception as error:
            log_debug(f"string_context: MemPalace query failed: {error}")
    result["neighbours"] = []
    uiproj = Path(project)
    if uiproj.is_file():
        try:
            key = str(uiproj.resolve())
            fit = _FIT_CACHE.get(key)
            if fit is None:
                fit = _FIT_CACHE[key] = _FitProject(uiproj)
            bmg = fit.source_bmg(block)
            if bmg is not None:
                to_text = getattr(fit.rules, "msg_to_editor_text", None)
                for index in range(max(0, string - 2), min(len(bmg.messages), string + 3)):
                    msg = bmg.messages[index]
                    result["neighbours"].append({
                        "string": index,
                        "text": to_text(msg) if to_text else "",
                        "parts": [_json_part(part) for part in msg.parts],
                    })
        except Exception as error:
            log_debug(f"string_context: source neighbours not read: {error}")
    result["translation"] = None
    session_path = project_dir / ".picoripi_session.json"
    if session_path.is_file():
        try:
            data = json.loads(session_path.read_text(encoding="utf-8")).get("edited_file_data") or []
            result["translation"] = data[block][string]
        except Exception as error:
            log_debug(f"string_context: session translation not read: {error}")
    return result


def ask_ai(prompt: str, system: str = "", settings_path: Optional[Path] = None) -> Dict[str, Any]:
    """One request to the AI provider that Picoripi translates with (``translation_config`` in settings.json, for
    example the Gemini proxy). It sends ``prompt`` (and ``system``) and returns the reply text. It changes no file."""
    from core.translation.providers import create_translation_provider
    path = settings_path or Path(SETTINGS_DIR) / "settings.json"
    config = json.loads(path.read_text(encoding="utf-8")).get("translation_config") or {}
    name = str(config.get("provider") or "")
    settings = (config.get("providers") or {}).get(name)
    if not settings:
        return {"error": f"no settings for the translation provider '{name}' in {path}"}
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    reply = create_translation_provider(name, settings).translate(messages)
    return {"provider": name, "model": settings.get("model", ""), "text": reply.text or ""}


# -- fonts -----------------------------------------------------------------------------


def _font_sources(project: str):
    from core.font_formats.sources import resolve
    path = Path(project)
    document = json.loads(path.read_text(encoding="utf-8"))
    rules = default_load_rules(document.get("plugin_name") or "default_plugin")
    return resolve(rules.get_font_sources(), document.get("metadata") or {})


def _font_source(project: str, label: str):
    from core.font_formats import is_supported
    source = next((s for s in _font_sources(project) if s.label == label), None)
    if source is None:
        raise ValueError(f"no font '{label}' in {project}; list_fonts names them")
    if not is_supported(source.format):
        raise ValueError(f"font format '{source.format}' is edited only in the font editor")
    return source


def list_fonts(project: str) -> List[Dict[str, Any]]:
    """The project's bitmap fonts (the plugin's font sources): label, format, file. Reads only."""
    return [{"label": s.label, "format": s.format, "file": s.translation_path or s.source_path}
            for s in _font_sources(project)]


def export_font(project: str, label: str, out_dir: str) -> Dict[str, Any]:
    """Write a font's sheets as PNG into ``out_dir``: ``sheet_<n>.png`` (the translation now) and
    ``original_<n>.png`` (the game's own), plus where each character's cell is. Changes no project file."""
    from core.font_formats import char_map, extract
    source = _font_source(project, label)
    metadata, sheets = extract(source.format, source.read_current(), source.params)
    _, originals = extract(source.format, source.read_original(), source.params)
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for index, (sheet, original) in enumerate(zip(sheets, originals)):
        sheet.save(folder / f"sheet_{index}.png")
        original.save(folder / f"original_{index}.png")
        files.append(str(folder / f"sheet_{index}.png"))
    gly = (metadata.get("GLY1") or [{}])[0]
    width, height = int(gly.get("cell_width", 0)), int(gly.get("cell_height", 0))
    columns, rows = int(gly.get("glyph_horizontal_count", 1)) or 1, int(gly.get("glyph_vertical_count", 1)) or 1
    cells = {}
    for char, glyph in char_map(metadata).items():
        page, slot = divmod(glyph, columns * rows)
        cells[char] = {"sheet": page, "x": slot % columns * width, "y": slot // columns * height}
    return {"format": source.format, "cell": [width, height], "sheets": files, "cells": cells}


def import_font(project: str, label: str, in_dir: str) -> Dict[str, Any]:
    """Write ``sheet_<n>.png`` from ``in_dir`` (as ``export_font`` wrote them, same sizes) into the font's
    translation file. The source is never written. Close the font in Picoripi's font editor first."""
    from PIL import Image

    from core.font_formats import extract, pack
    source = _font_source(project, label)
    current = source.read_current()
    metadata, sheets = extract(source.format, current, source.params)
    edited = []
    for index, sheet in enumerate(sheets):
        image = Image.open(Path(in_dir) / f"sheet_{index}.png").convert(sheet.mode)
        if image.size != sheet.size:
            raise ValueError(f"sheet_{index}.png is {image.size}, the font sheet is {sheet.size}")
        edited.append(image)
    data = pack(source.format, metadata, edited, current, source.params)
    changed = data != current
    if changed:
        source.write(data)
    return {"label": label, "changed": changed, "file": source.translation_path}
