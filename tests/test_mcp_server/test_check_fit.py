"""check_fit: width, window limits and tags of translated strings, read from the project files (no MCP needed)."""
import json
import shutil
from pathlib import Path

from core.project_library.plugin_facts import default_load_rules
from core.project_manager import ProjectManager
from mcp_server import tools
from test_review._rq_wp2_4_helpers import make_project

ROOT = Path(__file__).resolve().parents[2]


def test_check_fit_measures_lines_against_the_message_window(tmp_path):
    shutil.copy(ROOT / "tests/fixtures/review_queue/wp5/tp_save/synthetic_source.arc", tmp_path / "bmgres.arc")
    block = {"name": "zel_rq", "metadata": {"is_archive_member": True, "archive_rel_path": "bmgres.arc", "archive_file_name": "zel_rq.bmg"}}
    document = {"plugin_name": "zelda_bmg", "metadata": {"source_path": str(tmp_path)}, "blocks": [block]}
    (tmp_path / "project.uiproj").write_text(json.dumps(document), encoding="utf-8")
    items = [
        {"block": 0, "string": 3, "text": "Табличка: джерело Ордона"},
        {"block": 0, "string": 3, "text": "Ш" * 60},
        {"block": 0, "string": 4, "text": "Ти отримав рогатку!"},  # the source has colour tags
    ]
    result = tools.check_fit(str(tmp_path / "project.uiproj"), items)["items"]
    assert result[0]["problems"] == []
    assert result[0]["max_width"] > 0 and len(result[0]["lines"]) == 1
    assert result[1]["lines"][0]["over_max"] is True and result[1]["ok"] is False
    assert "ZBMG_TAG_WARNING" in [problem["id"] for problem in result[2]["problems"]]


def test_check_fit_measures_a_game_without_bfn_fonts_with_the_editor_font(tmp_path):
    project = make_project(tmp_path, {"a": ["Hello."]})
    (project.parent / "project_settings.json").write_text(
        json.dumps({"game_dialog_max_width_pixels": 300, "line_width_warning_threshold_pixels": 300}), encoding="utf-8")
    (project.parent / "font_maps").mkdir()
    (project.parent / "font_maps" / "wide.json").write_text(json.dumps({"W": {"width": 100}}), encoding="utf-8")
    manager = ProjectManager()
    manager.load(project)
    manager.sync_project_files(plugin=default_load_rules("plain_text"))

    result = tools.check_fit(str(project), [{"block": 0, "string": 0, "text": "WWWW"}])

    assert result["width_checked"] is True
    assert result["items"][0]["lines"][0]["px"] == 400 and result["items"][0]["lines"][0]["over_max"] is True

    guessed = tools.check_fit(str(project), [{"block": 0, "string": 0, "text": "WЖ"}])   # no width for "Ж"
    assert guessed["width_checked"] is False and guessed["missing_letters"] == "Ж"


def test_check_fit_rules_see_the_project_and_the_measured_string(tmp_path):
    """A plugin that finds a block's file through the project manager (TotK family) can do so in a fit check,
    and measures with the indexes of the string being checked."""
    shutil.copy(ROOT / "tests/fixtures/review_queue/wp5/tp_save/synthetic_source.arc", tmp_path / "bmgres.arc")
    block = {"name": "zel_rq", "metadata": {"is_archive_member": True, "archive_rel_path": "bmgres.arc", "archive_file_name": "zel_rq.bmg"}}
    document = {"plugin_name": "zelda_bmg", "metadata": {"source_path": str(tmp_path)}, "blocks": [block]}
    project = tmp_path / "project.uiproj"
    project.write_text(json.dumps(document), encoding="utf-8")
    before = project.read_bytes()
    tools.check_fit(str(project), [{"block": 0, "string": 3, "text": "x"}])
    rules = tools._FIT_CACHE[str(project.resolve())].rules
    assert rules.mw.project_manager.project.blocks[0].name == "zel_rq"
    seen = []
    rules.calculate_string_width_override = lambda line, font_map, *rest: seen.append(
        (rules.problem_analyzer._current_scan_block_idx, rules.problem_analyzer._current_scan_string_idx)) or 10
    tools.check_fit(str(project), [{"block": 0, "string": 4, "text": "x"}])
    assert seen and seen[0] == (0, 4)
    assert project.read_bytes() == before   # the fit check never saves the project
