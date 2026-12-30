"""python -m mcp_server.reflow: a dry run changes nothing; --write backs up, writes, and a second run is quiet."""
import json

from mcp_server import reflow, translate
from test_mcp_server.test_translate import _hashes
from test_review._rq_wp2_4_helpers import make_project

SOURCE = ["We are heading\\nnorth.", "Come back tomorrow."]
BROKEN = "Ми рушаємо на\nсам\nпівніч."
FIXED = "Ми рушаємо на сам північ."


def _project(tmp_path, source=SOURCE):
    """A plain_text project (its lines are separated by the text \\n) with a 300 px window and one bad break."""
    project = make_project(tmp_path, {"a": source})
    settings = project.parent / "project_settings.json"
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.is_file() else {}
    data.update(game_dialog_max_width_pixels=300, line_width_warning_threshold_pixels=300)
    settings.write_text(json.dumps(data), encoding="utf-8")
    from core.project_library.plugin_facts import default_load_rules
    from core.project_manager import ProjectManager
    manager = ProjectManager()
    manager.load(project)
    manager.sync_project_files(plugin=default_load_rules("plain_text"))
    translate.write_translations(str(project), [{"block": 0, "string": 0, "text": BROKEN.replace("\n", "\\n")}])
    return project


def test_a_dry_run_reports_and_writes_nothing(tmp_path):
    project = _project(tmp_path)
    before = _hashes(tmp_path)

    result = reflow.reflow_project(str(project))

    assert _hashes(tmp_path) == before
    assert [(c["string"], c["new"]) for c in result["changes"]] == [(0, FIXED)]
    assert result["written"] == 0 and result["needs_rewording"] == []
    assert FIXED in reflow.report_html(result)


def test_letters_without_a_width_keep_their_lines(tmp_path, monkeypatch):
    project = _project(tmp_path)
    monkeypatch.setattr(reflow._Project, "font", lambda self, b, s: {"a": {"width": 8}})

    result = reflow.reflow_project(str(project))

    assert result["changes"] == []
    assert result["skipped_strings"] == {"the font width table lacks letters of the text": 1}


def test_a_too_wide_line_that_is_shown_as_typed_is_listed(tmp_path, monkeypatch):
    project = _project(tmp_path)
    translate.write_translations(str(project), [{"block": 0, "string": 1, "text": "Приходь " * 20}])
    monkeypatch.setattr(reflow, "layout_class_for", lambda *args: "lines")    # the editor: shown as typed

    result = reflow.reflow_project(str(project))

    assert [item["string"] for item in result["too_wide_typed"]] == [1]
    assert result["changes"] == []


def test_writing_backs_up_the_files_and_leaves_nothing_to_do(tmp_path, monkeypatch):
    project = _project(tmp_path)
    monkeypatch.setattr(reflow, "_gui_running", lambda: False)

    result = reflow.reflow_project(str(project), write=True)

    assert result["written"] == 1
    assert FIXED in (tmp_path / "translation" / "a.txt").read_text(encoding="utf-8")
    backup = next((project.parent / "reflow_backup").iterdir())
    assert any("на\\nсам" in path.read_text(encoding="utf-8", errors="ignore") for path in backup.glob("*_a.txt"))
    assert reflow.reflow_project(str(project))["changes"] == []


def test_an_open_editor_stops_the_write(tmp_path, monkeypatch):
    project = _project(tmp_path)
    monkeypatch.setattr(reflow, "_gui_running", lambda: True)
    before = _hashes(tmp_path)

    result = reflow.reflow_project(str(project), write=True)

    assert "Picoripi is open" in result["error"] and _hashes(tmp_path) == before


def test_widths_that_the_original_does_not_fit_stop_the_write(tmp_path, monkeypatch):
    project = _project(tmp_path)
    settings = project.parent / "project_settings.json"
    data = json.loads(settings.read_text(encoding="utf-8"))
    data.update(game_dialog_max_width_pixels=30, line_width_warning_threshold_pixels=30)
    settings.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(reflow, "_gui_running", lambda: False)
    before = _hashes(tmp_path)

    result = reflow.reflow_project(str(project), write=True)

    assert "set the widths first" in result["error"] and _hashes(tmp_path) == before


def test_a_game_without_described_pages_gets_no_new_empty_line(tmp_path):
    project = _project(tmp_path)
    text = BROKEN.replace("\n", "\\n") + "\\n\\nСпокійно."
    translate.write_translations(str(project), [{"block": 0, "string": 0, "text": text}])

    result = reflow.reflow_project(str(project))

    assert result["changes"] == [] and result["skipped_strings"]["a shorter page would add an empty line"] == 1


def test_a_width_that_no_original_comes_near_is_not_trusted(tmp_path):
    project = _project(tmp_path, SOURCE + ["Ok."] * reflow._PROVEN_STRINGS)
    translate.write_translations(str(project), [{"block": 0, "string": 2 + number, "text": "Так."}
                                                for number in range(reflow._PROVEN_STRINGS)])

    result = reflow.reflow_project(str(project))

    assert result["changes"] == [] and list(result["unconfirmed_widths"]) == [300]


def test_a_string_changed_after_the_check_is_not_overwritten(tmp_path):
    project = _project(tmp_path)

    result = translate.write_translations(str(project), [{"block": 0, "string": 0, "text": FIXED, "old": "інше"}])

    assert result == {"written": 0, "changed_since": [[0, 0]]}
