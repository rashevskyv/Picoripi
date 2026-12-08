"""Series glossary: a log of translation edits, so every game of the series can review the changed terms once."""
import json
from pathlib import Path
from typing import Dict, List, Tuple

from utils.atomic_io import atomic_write_text


def _log_path(glossary_path: Path) -> Path:
    return Path(glossary_path).with_name("pending_changes.json")


def _load(glossary_path: Path) -> dict:
    try:
        data = json.loads(_log_path(glossary_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("changes", [])
    data.setdefault("reviewed", {})
    return data


def _save(glossary_path: Path, data: dict) -> None:
    atomic_write_text(_log_path(glossary_path), json.dumps(data, ensure_ascii=False, indent=1))


def record_change(glossary_path: Path, original: str, previous: str, translation: str, project_key: str) -> None:
    """Log one edit. The project that made it has already reviewed it."""
    data = _load(glossary_path)
    seq = max((c["seq"] for c in data["changes"]), default=0) + 1
    data["changes"].append({"seq": seq, "original": original, "previous": previous, "translation": translation})
    data["reviewed"][project_key] = seq
    _save(glossary_path, data)


def pending_changes(glossary_path: Path, project_key: str) -> List[Tuple[str, str, str]]:
    """(original, first previous, latest translation) of every term edited since this project last reviewed."""
    data = _load(glossary_path)
    seen = data["reviewed"].get(project_key, 0)
    merged: Dict[str, List[str]] = {}
    for change in data["changes"]:
        if change["seq"] > seen:
            first = merged.setdefault(change["original"], [change["previous"], change["translation"]])
            first[1] = change["translation"]
    return [(key, prev, new) for key, (prev, new) in merged.items() if prev != new]


def mark_reviewed(glossary_path: Path, project_key: str) -> None:
    """This project has seen every logged edit."""
    data = _load(glossary_path)
    top = max((c["seq"] for c in data["changes"]), default=0)
    if data["reviewed"].get(project_key) != top:
        data["reviewed"][project_key] = top
        _save(glossary_path, data)


def record_uses(glossary_path: Path, project_key: str, name: str, counts: Dict[str, int]) -> None:
    """Remember which terms this game's text contains, so the other games can show where a term is used."""
    data = _load(glossary_path)
    uses = {term: count for term, count in counts.items() if count}
    if data.setdefault("uses", {}).get(project_key) != {"name": name, "terms": uses}:
        data["uses"][project_key] = {"name": name, "terms": uses}
        _save(glossary_path, data)


def term_games(glossary_path: Path) -> Dict[str, List[Tuple[str, int, bool]]]:
    """term -> [(game name, mentions, edited since that game last reviewed)] for every game seen using it."""
    data = _load(glossary_path)
    last_change: Dict[str, int] = {}
    for change in data["changes"]:
        last_change[change["original"]] = change["seq"]
    result: Dict[str, List[Tuple[str, int, bool]]] = {}
    for key, info in data.get("uses", {}).items():
        seen = data["reviewed"].get(key, 0)
        for term, count in info["terms"].items():
            result.setdefault(term, []).append((info["name"], count, last_change.get(term, 0) > seen))
    return result
