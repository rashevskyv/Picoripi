import pytest
pytestmark = pytest.mark.serial
from dialogs.search_review_dialog import SearchReviewDialog
from PyQt6.QtCore import Qt

def test_SearchReviewDialog_init(qapp):
    text = "Hello World\nThis is a test\nHello again"
    line_numbers = [0, 1, 2]
    dialog = SearchReviewDialog(None, text, "Hello", line_numbers=line_numbers)
    
    assert dialog.query == "Hello"
    assert dialog.case_sensitive is False
    assert dialog.is_fuzzy is False
    assert dialog.windowTitle() == "Advanced Search & Replace"

def test_SearchReviewDialog_find_matches(qapp):
    text = "Hello World\nThis is a test\nHello again"
    line_numbers = [0, 1, 2]
    
    # 1. Exact case-insensitive search
    dialog = SearchReviewDialog(None, text, "hello", line_numbers=line_numbers, case_sensitive=False)
    dialog.find_matches()
    
    # Matches: "Hello" at line 0, "Hello" at line 2
    assert len(dialog.items_to_review) == 2
    assert dialog.items_to_review[0][2] == "Hello" # Matched word
    assert dialog.items_to_review[0][3] == 0 # Line index
    assert dialog.items_to_review[1][2] == "Hello"
    assert dialog.items_to_review[1][3] == 2

    # 2. Case-sensitive search
    dialog_cs = SearchReviewDialog(None, text, "hello", line_numbers=line_numbers, case_sensitive=True)
    dialog_cs.find_matches()
    assert len(dialog_cs.items_to_review) == 0 # "hello" with lowercase does not match "Hello"

def test_SearchReviewDialog_replace(qapp):
    text = "Hello World\nThis is a test\nHello again"
    line_numbers = [0, 1, 2]
    
    dialog = SearchReviewDialog(None, text, "Hello", line_numbers=line_numbers)
    dialog.find_matches()
    dialog.pre_highlight_all_matches()
    dialog.show_current_item()
    
    # Setup replacement text
    dialog.replace_input.setText("Hi")
    dialog.replace_match()
    
    # First match "Hello" (len 5) replaced with "Hi" (len 2)
    # Remaining text should start with "Hi World"
    assert dialog.current_text.startswith("Hi World")
    
    # The second match offset should have been shifted by -3
    # Original second "Hello" was at start of line 2 (offset 27)
    # With shift, it should be correctly shifted.
    assert len(dialog.items_to_review) == 1
    # Match list should be updated
    assert dialog.items_to_review[0][2] == "Hello"

def test_SearchReviewDialog_replace_all(qapp):
    text = "Hello World\nThis is a test\nHello again"
    line_numbers = [0, 1, 2]
    
    dialog = SearchReviewDialog(None, text, "Hello", line_numbers=line_numbers)
    dialog.find_matches()
    dialog.pre_highlight_all_matches()
    dialog.show_current_item()
    
    dialog.replace_input.setText("Greetings")
    dialog.replace_all_matches()
    
    # All "Hello" replaced by "Greetings"
    assert "Greetings World" in dialog.current_text
    assert "Greetings again" in dialog.current_text
    assert "Hello" not in dialog.current_text
    assert len(dialog.items_to_review) == 0

def test_SearchReviewDialog_multiblock(qapp):
    text = "Hello block 1\nHello again\nWorld block 2\nHello block 2"
    line_numbers = [0, 1, 0, 1]
    block_indices = [0, 0, 1, 1]
    
    dialog = SearchReviewDialog(
        None, text, "Hello", line_numbers=line_numbers, block_indices=block_indices
    )
    dialog.find_matches()
    dialog.pre_highlight_all_matches()
    
    # Matches:
    # 1. "Hello" at block 0, string 0 (line_idx 0)
    # 2. "Hello" at block 0, string 1 (line_idx 1)
    # 3. "Hello" at block 1, string 1 (line_idx 3)
    assert len(dialog.items_to_review) == 3
    
    assert dialog.items_to_review[0][3] == 0  # line_idx 0
    assert dialog.items_to_review[1][3] == 1  # line_idx 1
    assert dialog.items_to_review[2][3] == 3  # line_idx 3

    assert dialog.block_indices[0] == 0
    assert dialog.block_indices[1] == 0
    assert dialog.block_indices[2] == 1
    assert dialog.block_indices[3] == 1

def test_ScriptRunnerDialog_init(qapp, tmp_path):
    from dialogs.script_runner_dialog import ScriptRunnerDialog
    
    script = tmp_path / "test_script.bat"
    script.write_text("echo Hello", encoding="utf-8")
    
    dialog = ScriptRunnerDialog(None, str(script))
    
    assert dialog.script_path == str(script)
    assert dialog.status_label.text() in ("Running script...", "Starting external script...")
    assert dialog.stop_button.isEnabled() is True
    
    # Wait for process to complete to clean up
    if dialog.process:
        dialog.process.waitForFinished(3000)

def test_ScriptRunnerDialog_stdin(qapp, tmp_path):
    from dialogs.script_runner_dialog import ScriptRunnerDialog
    import os
    
    script = tmp_path / "test_stdin.bat" if os.name == 'nt' else tmp_path / "test_stdin.sh"
    if os.name == 'nt':
        script.write_text("@echo off\nset /p var=\necho InputWas:%var%", encoding="utf-8")
    else:
        script.write_text("#!/bin/sh\nread var\necho \"InputWas:$var\"", encoding="utf-8")
        script.chmod(0o755)
        
    dialog = ScriptRunnerDialog(None, str(script))
    
    dialog.process.waitForStarted(1000)
    
    # Type input and send
    dialog.input_edit.setText("HelloStdin")
    dialog.send_input()
    
    dialog.process.waitForFinished(3000)
    
    output_text = dialog.console_edit.toPlainText()
    assert "HelloStdin" in output_text

def test_adjust_replacement_case():
    from dialogs.search_review_dialog import adjust_replacement_case
    
    # 1. User priority (replacement starts with capital letter)
    assert adjust_replacement_case("test", "Replacement", True) == "Replacement"
    assert adjust_replacement_case("TEST", "Replacement", True) == "Replacement"
    assert adjust_replacement_case("Test", "Replacement", False) == "Replacement"
    
    # 2. Match case is False
    assert adjust_replacement_case("TEST", "replacement", False) == "replacement"
    assert adjust_replacement_case("Test", "replacement", False) == "replacement"
    assert adjust_replacement_case("test", "replacement", False) == "replacement"
    
    # 3. Match case is True, replacement is lowercase
    # Original is completely lowercase -> replacement remains lowercase
    assert adjust_replacement_case("original", "replacement", True) == "replacement"
    
    # Original is capitalized -> replacement is capitalized
    assert adjust_replacement_case("Original", "replacement", True) == "Replacement"
    assert adjust_replacement_case("O", "replacement", True) == "Replacement"
    assert adjust_replacement_case("O", "r", True) == "R"
    
    # Original is all uppercase -> replacement is all uppercase
    assert adjust_replacement_case("ORIGINAL", "replacement", True) == "REPLACEMENT"
    assert adjust_replacement_case("ORIGINAL", "replacemenT", True) == "REPLACEMENT"
    
    # Empty cases or non-letter start cases
    assert adjust_replacement_case("Original", "", True) == ""
    assert adjust_replacement_case("Original", "123replacement", True) == "123replacement"

def test_SearchReviewDialog_replace_match_case(qapp):
    text = "Hello World\nThis is a test\nHello again"
    line_numbers = [0, 1, 2]
    
    dialog = SearchReviewDialog(None, text, "Hello", line_numbers=line_numbers)
    dialog.find_matches()
    dialog.pre_highlight_all_matches()
    dialog.show_current_item()
    
    # Enable match case on replace
    dialog.match_case_replace_checkbox.setChecked(True)
    dialog.replace_input.setText("hi")
    
    # First match is "Hello" (capitalized).
    # Since match case is on, "hi" should become "Hi".
    dialog.replace_match()
    assert dialog.current_text.startswith("Hi World")
    
    # Remaining matches: "Hello again"
    assert len(dialog.items_to_review) == 1
    assert dialog.items_to_review[0][2] == "Hello"

def test_SearchReviewDialog_replace_all_match_case(qapp):
    text = "hello World\nThis is a test\nHELLO again\nHello friend"
    line_numbers = [0, 1, 2, 3]
    
    dialog = SearchReviewDialog(None, text, "hello", line_numbers=line_numbers, case_sensitive=False)
    dialog.find_matches()
    dialog.pre_highlight_all_matches()
    dialog.show_current_item()
    
    # Enable match case on replace
    dialog.match_case_replace_checkbox.setChecked(True)
    dialog.replace_input.setText("greetings")
    
    dialog.replace_all_matches()
    
    # 1. "hello" (lowercase) -> "greetings"
    # 2. "HELLO" (uppercase) -> "GREETINGS"
    # 3. "Hello" (capitalized) -> "Greetings"
    assert "greetings World" in dialog.current_text
    assert "GREETINGS again" in dialog.current_text
    assert "Greetings friend" in dialog.current_text
    assert len(dialog.items_to_review) == 0

def test_SearchReviewDialog_empty_query_instant_open(qapp):
    dialog = SearchReviewDialog(None, "", "", line_numbers=[])
    assert dialog.current_text == ""
    assert len(dialog.items_to_review) == 0

def test_SearchReviewDialog_dynamic_search(qapp):
    from unittest.mock import MagicMock
    
    mock_main_window = MagicMock()
    mock_main_window.data_store.data = [
        ["Line 1 in block 0", "Line 2 in block 0"],
        ["Another line in block 1"]
    ]
    mock_main_window.data_store.edited_data = {}
    mock_main_window.data_store.current_block_idx = 0
    mock_main_window.data_store.current_string_idx = 0
    
    def get_text(b, s):
        return mock_main_window.data_store.data[b][s], None
        
    mock_main_window.data_processor.get_current_string_text.side_effect = get_text
    mock_main_window.undo_manager = None
    mock_main_window.project_manager = None
    mock_main_window.ui_updater = None
    
    # Use mock QMainWindow to pass isinstance(parent, QMainWindow) checks
    from PyQt6.QtWidgets import QMainWindow
    class MockMainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.data_store = mock_main_window.data_store
            self.data_processor = mock_main_window.data_processor
            self.undo_manager = None
            self.project_manager = None
            self.ui_updater = None
            
    mw = MockMainWindow()
    
    dialog = SearchReviewDialog(mw, "", "", line_numbers=[])
    assert dialog.current_text == ""
    assert len(dialog.items_to_review) == 0
    
    dialog.find_input.setText("line")
    dialog.perform_search()
    
    assert len(dialog.items_to_review) == 3
    assert dialog.items_to_review[0][2] == "Line"
    assert dialog.items_to_review[2][2] == "line"

def test_SearchReviewDialog_custom_line_numbers_structure(qapp):
    text = "Hello World\nLine 2\nHello again"
    line_numbers = [10, 11, 12]
    
    dialog = SearchReviewDialog(None, text, "Hello", line_numbers=line_numbers)
    
    assert dialog.text_edit.custom_line_numbers[0] == 11
    assert dialog.text_edit.custom_line_numbers[1] == 12
    assert dialog.text_edit.custom_line_numbers[2] == 13

    assert dialog.text_edit.custom_subline_numbers[0] == 1
    assert dialog.text_edit.custom_subline_numbers[1] == 1
    assert dialog.text_edit.custom_subline_numbers[2] == 1

def test_SearchReviewDialog_undo_redo_sync(qapp):
    from unittest.mock import MagicMock
    from core.undo_manager import UndoManager, UndoAction
    from PyQt6.QtWidgets import QMainWindow
    
    class MockMainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.data_store = MagicMock()
            self.data_processor = MagicMock()
            self.undo_manager = None
            self.project_manager = None
            self.ui_updater = MagicMock()
            self.is_programmatically_changing_text = False
            self.current_game_rules = MagicMock()
            
    mw = MockMainWindow()
    undo_mgr = UndoManager(mw)
    mw.undo_manager = undo_mgr
    
    dialog = SearchReviewDialog(mw, "hello world", "hello", line_numbers=[0])
    refreshes = []
    dialog.refresh_from_project = lambda: refreshes.append("refresh")

    action = UndoAction("TEXT_EDIT", 0, 0, "old text", "new text", 123.45)
    undo_mgr.undo_stack.append(action)

    undo_mgr.undo()
    assert refreshes == ["refresh"]

    undo_mgr.redo()
    assert refreshes == ["refresh", "refresh"]

    dialog.close()

def test_lnet_keyboard_handler_dialog_fallback(qapp):
    from unittest.mock import MagicMock
    from components.editor.lnet_keyboard_handler import LNETKeyboardHandler
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtCore import QEvent
    from PyQt6.QtWidgets import QMainWindow, QDialog
    
    class MockMainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.undo_typing_action = MagicMock()
            self.redo_typing_action = MagicMock()
            self.current_game_rules = None
            
    mw = MockMainWindow()
    dialog = QDialog(mw)
    
    from components.editor.line_numbered_text_edit import LineNumberedTextEdit
    editor = LineNumberedTextEdit(dialog)
    handler = LNETKeyboardHandler(editor)
    
    event_undo = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_Z,
        Qt.KeyboardModifier.ControlModifier,
        "z"
    )
    
    consumed = handler.handle_key_press(event_undo)
    assert consumed is True
    assert mw.undo_typing_action.trigger.called
    
    event_redo = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_Y,
        Qt.KeyboardModifier.ControlModifier,
        "y"
    )
    
    consumed_redo = handler.handle_key_press(event_redo)
    assert consumed_redo is True
    assert mw.redo_typing_action.trigger.called

    dialog.close()
    mw.close()



def test_SearchReviewDialog_alias_tag_is_found_and_replaced_by_a_word(qapp):
    from types import SimpleNamespace
    text = "Але {escape:0:0000} урятував\nНічого"
    dialog = SearchReviewDialog(None, text, "{F:Link}", line_numbers=[0, 1], ignore_tags=False)
    window = SimpleNamespace(default_tag_mappings={"{F:Link}": "{escape:0:0000}"})
    dialog._find_main_window = lambda: window
    dialog.find_matches()
    assert [item[2] for item in dialog.items_to_review] == ["{escape:0:0000}"]
    dialog.replace_input.setText("Лінк")
    dialog.replace_all_matches()
    assert dialog.current_text.startswith("Але Лінк урятував")


def test_SearchReviewDialog_replace_text_may_be_an_alias_tag(qapp):
    from types import SimpleNamespace
    dialog = SearchReviewDialog(None, "Але Лінк урятував", "Лінк", line_numbers=[0])
    dialog._find_main_window = lambda: SimpleNamespace(default_tag_mappings={"{F:Link}": "{escape:0:0000}"})
    dialog.find_matches()
    dialog.replace_input.setText("{F:Link}")
    dialog.replace_all_matches()
    assert dialog.current_text == "Але {escape:0:0000} урятував"


def test_SearchReviewDialog_tag_query_searches_with_tags_kept(qtbot):
    from dialogs.search_review_dialog import SearchReviewDialog
    dialog = SearchReviewDialog(None, "Hi {escape:0:0000}!", "{escape:0:0000}", line_numbers=[0], ignore_tags=True)
    qtbot.addWidget(dialog)
    assert dialog.ignore_tags is False
    dialog.find_matches()
    assert len(dialog.items_to_review) == 1


def test_SearchReviewDialog_apply_replacements_keeps_unticked_matches_at_new_offsets(qtbot):
    from dialogs.search_review_dialog import SearchReviewDialog
    dialog = SearchReviewDialog(None, "Link and Link and Link", "Link", line_numbers=[0], ignore_tags=False)
    qtbot.addWidget(dialog)
    dialog.find_matches()
    dialog._apply_replacements(["Лінк", None, "Лінка"])
    assert dialog.current_text == "Лінк and Link and Лінка"
    assert [(s, e) for s, e, _, _ in dialog.items_to_review] == [(9, 13)]


def test_SearchReviewDialog_wizard_edits_whole_project_strings_and_double_click_navigates(qtbot, monkeypatch):
    from types import SimpleNamespace
    from dialogs.search_review_dialog import SearchReviewDialog
    dialog = SearchReviewDialog(None, "Hi {escape:0:0000}!\nBye {escape:0:0000}.", "{F:Link}", line_numbers=[0, 1], ignore_tags=False, block_idx=0)
    qtbot.addWidget(dialog)
    edited = {}
    texts = {(0, 0): "Hi {escape:0:0000}!\nSecond line", (0, 1): "Bye {escape:0:0000}."}
    window = SimpleNamespace(
        default_tag_mappings={"{F:Link}": "{escape:0:0000}"},
        data_store=SimpleNamespace(data=[["a", "b"]], physical_block_idx=-1, current_string_idx=-1),
        data_processor=SimpleNamespace(
            _get_string_from_source=lambda b, s, d, n: "orig",
            get_current_string_text=lambda b, s: (edited.get((b, s), texts[(b, s)]), "x"),
            update_edited_data=lambda b, s, t, skip_ui_refresh=False: edited.__setitem__((b, s), t)),
        ui_updater=SimpleNamespace(update_block_item_text_with_problem_count=lambda b: None),
    )
    jumps = []
    monkeypatch.setattr(dialog, "_find_main_window", lambda: window)
    monkeypatch.setattr(dialog, "save_changes_to_project", lambda *a, **k: None)
    monkeypatch.setattr(dialog, "perform_search", lambda: None)
    monkeypatch.setattr(dialog, "_navigate_to_block_and_string", lambda b, s: jumps.append((b, s)))
    dialog.find_matches()
    dialog.replace_input.setText("Лінк")
    dialog.replace_with_wizard()
    wizard = dialog._wizard_dialog
    qtbot.addWidget(wizard)
    assert wizard._translation_edit.toPlainText() == "Hi Лінк!\nSecond line"
    wizard._apply_current(next_item=False)
    assert edited == {(0, 0): "Hi Лінк!\nSecond line"}
    wizard._on_occurrence_double_clicked(None)
    assert jumps == [(0, 0)]


def test_glossary_update_dialog_replacement_is_editable(qtbot):
    from types import SimpleNamespace
    from components.glossary_translation_update_dialog import GlossaryTranslationUpdateDialog
    occ = SimpleNamespace(block_idx=0, string_idx=0, line_idx=0)
    dialog = GlossaryTranslationUpdateDialog(
        parent=None, term="{F:Link}", old_translation="{escape:0:0000}", new_translation="", occurrences=[occ],
        get_original_text=lambda o: "orig", get_current_translation=lambda o: "Ти {escape:0:0000}, так?",
        apply_translation=lambda o, t: None)
    qtbot.addWidget(dialog)
    dialog._new_translation_edit.setText("Лінк")
    assert dialog._translation_edit.toPlainText() == "Ти Лінк, так?"
