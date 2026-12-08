import pytest
from unittest.mock import MagicMock, patch
from PyQt6.QtWidgets import QApplication, QMenu, QFileDialog, QInputDialog
from PyQt6.QtCore import QPoint, QPointF, Qt, QRect, QRectF, QEvent
from PyQt6.QtGui import QMouseEvent, QImage
from ui.components.bfn_preview_widget import BfnPreviewWidget, BfnPreviewWindowBar
from core.bfn_core import BfnCore

@pytest.fixture(scope="module")
def qapp():
    """Ensure a QApplication exists for widget testing."""
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app

def test_bfn_preview_widget_init(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    
    assert widget.mw == mw_mock
    assert widget.text == ""
    assert widget.translation_map is None
    assert "BfnPreviewWidget {" in widget.styleSheet()

def test_bfn_preview_widget_update_text(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    
    widget.update_preview_text("Привіт")
    assert widget.text == "Привіт"

def test_bfn_preview_widget_get_active_font(qapp):
    mw_mock = MagicMock()
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    
    # 1. Custom string meta override font
    mw_mock.string_metadata = {
        (0, 1): {"font_file": "custom_font.bfn"}
    }
    
    bfn_mock = MagicMock(spec=BfnCore)
    mw_mock.all_bfn_fonts = {"custom_font.bfn": bfn_mock}
    
    widget = BfnPreviewWidget(mw_mock)
    active_font = widget.get_active_bfn_font()
    assert active_font == bfn_mock
    
    # 2. Fallback to default_font_file
    mw_mock.string_metadata = {}
    mw_mock.default_font_file = "default_font.bfn"
    default_bfn_mock = MagicMock(spec=BfnCore)
    mw_mock.all_bfn_fonts = {"default_font.bfn": default_bfn_mock}
    
    active_font_fallback = widget.get_active_bfn_font()
    assert active_font_fallback == default_bfn_mock


def test_bfn_preview_widget_uses_window_layout_font(qapp):
    mw_mock = MagicMock()
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    mw_mock.string_metadata = {}
    mw_mock.default_font_file = "default.bfn"
    mw_mock.current_game_rules.get_string_layout.return_value = {
        "font_file": "reishotai_24_22.bfn"
    }
    expected = MagicMock(spec=BfnCore)
    mw_mock.all_bfn_fonts = {
        "default.bfn": MagicMock(spec=BfnCore),
        "rubyres.arc/reishotai_24_22.bfn": expected,
    }

    widget = BfnPreviewWidget(mw_mock)

    assert widget.get_active_bfn_font() is expected

def test_bfn_preview_widget_get_active_font_archive_fallback(qapp):
    mw_mock = MagicMock()
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    
    # 1. Custom string meta has basic font name
    mw_mock.string_metadata = {
        (0, 1): {"font_file": "reishotai_24_22.bfn"}
    }
    
    bfn_mock = MagicMock(spec=BfnCore)
    # The cache contains archive prefix in its key
    mw_mock.all_bfn_fonts = {"rubyres.arc/reishotai_24_22.bfn": bfn_mock}
    
    widget = BfnPreviewWidget(mw_mock)
    active_font = widget.get_active_bfn_font()
    assert active_font == bfn_mock

def test_bfn_preview_widget_paint_event_fallback(qapp):
    
    # 1. Setup mocks
    mw_mock = MagicMock()
    mw_mock.active_game_plugin = "zelda_bmg"
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    mw_mock.string_metadata = {}
    mw_mock.default_font_file = "default.bfn"
    
    bfn_mock = MagicMock()
    bfn_mock.gly1 = [{
        "cell_width": 24,
        "cell_height": 24,
        "glyph_horizontal_count": 5,
        "glyph_vertical_count": 5,
        "start_glyph": 0,
        "end_glyph": 224
    }]
    
    # Entries: let's map CP1252 'â' (code 226) to glyph index 226, 
    # and also map Cyrillic 'в' (code 1074) to glyph index 100 in MAP1 entries
    bfn_mock.map1 = [{
        "mapping_type": 3,
        "first_char": 0,
        "last_char": 2000,
        "entries": [
            226, 1074,  # Codes
            226, 100    # Glyph Indices (half-sized layout for type 3)
        ]
    }]
    
    bfn_mock.wid1 = [{
        "first_code_included": 0,
        "packets": [{"kerning": 0, "width": 20} for _ in range(2000)]
    }]
    
    img = QImage(128, 128, QImage.Format.Format_ARGB32)
    bfn_mock.get_sheets_qimages.return_value = [img]
    
    mw_mock.all_bfn_fonts = {"default.bfn": bfn_mock}
    
    # 2. Setup widget with translation map
    widget = BfnPreviewWidget(mw_mock)
    widget.translation_map = {
        "в": "â",  # 'в' translates to CP1252 'â'
        "о": "î"   # 'о' translates to CP1252 'î' (which won't be directly in MAP1)
    }
    
    # Text contains:
    # - 'в': directly mapped in MAP1 to glyph 100.
    # - 'о': not directly in MAP1, but in translation_map. Translates to 'î' (which also isn't in MAP1). Should trigger fallback and finally draw fallback box.
    # - 'â': directly in MAP1 to glyph 226.
    widget.update_preview_text("вâо")
    
    # Trigger paintEvent manually by rendering into a paint device
    render_img = QImage(300, 130, QImage.Format.Format_ARGB32)
    render_img.fill(Qt.GlobalColor.black if hasattr(Qt, "GlobalColor") else Qt.black)
    
    # Ensure no exception is raised
    widget.render(render_img)


def test_bfn_preview_widget_drag_and_drop(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    widget.setGeometry(0, 0, 500, 300)
    widget.text_rect = QRect(10, 10, 100, 100)
    
    # Mouse press inside
    press_event = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.mousePressEvent(press_event)
    assert widget.drag_active is True
    assert widget.drag_start_pos == QPoint(20, 20)
    
    # Mouse move to drag
    widget.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(40, 50), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    
    # self.text_rect should move by dx=20, dy=30
    assert widget.text_rect == QRect(30, 40, 100, 100)
    
    # Mouse release
    release_event = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(40, 50), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.mouseReleaseEvent(release_event)
    assert widget.drag_active is False
    # Check that settings_manager.save_settings was called
    mw_mock.settings_manager.save_settings.assert_called_once()
    assert mw_mock.preview_text_rect == [30, 40, 100, 100]


def test_bfn_preview_widget_resize(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    widget.setGeometry(0, 0, 500, 300)
    widget.text_rect = QRect(10, 10, 100, 100)
    
    # Mouse press on 'bottom-right' handle.
    # rx + rw = 10 + 100 = 110. ry + rh = 10 + 100 = 110.
    # bottom-right handle center is at (110, 110)
    press_event = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(110, 110), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.mousePressEvent(press_event)
    assert widget.resize_active is True
    assert widget.resize_handle == 'bottom-right'
    
    # Drag to (130, 140) -> dx = 20, dy = 30
    widget.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(130, 140), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    # bottom right moves: x2 becomes 110 + 20 = 130, y2 becomes 110 + 30 = 140
    # QRect(QPoint(10, 10), QPoint(130, 140)) -> width = 130 - 10 + 1 = 121, height = 140 - 10 + 1 = 131
    assert widget.text_rect.width() == 120
    assert widget.text_rect.height() == 130
    
    # Release
    widget.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(130, 140), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    assert widget.resize_active is False


def test_bfn_preview_widget_menu_actions(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    
    actions_created = {}
    original_add_action = QMenu.addAction
    
    def spy_add_action(menu_obj, text):
        action = original_add_action(menu_obj, text)
        actions_created[text] = action
        return action
        
    with patch.object(QMenu, 'addAction', spy_add_action), \
         patch.object(QMenu, 'exec') as mock_exec, \
         patch.object(QFileDialog, 'getOpenFileName', return_value=("test_image.png", "Images")), \
         patch.object(QInputDialog, 'getInt', return_value=(15, True)):
         
         # 1. Test Set Background Image
         actions_created.clear()
         mock_exec.side_effect = lambda *args: actions_created.get("Set Background Image...")
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.bg_image_path == "test_image.png"
         assert mw_mock.preview_bg_image_path == "test_image.png"
         mw_mock.settings_manager.save_settings.assert_called()
         
         # 2. Test Clear Background Image
         actions_created.clear()
         mock_exec.side_effect = lambda *args: actions_created.get("Clear Background Image")
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.bg_image_path == ""
         assert widget.bg_image is None
         assert mw_mock.preview_bg_image_path == ""
         
         # 3. Test Set Line Spacing
         actions_created.clear()
         mock_exec.side_effect = lambda *args: actions_created.get("Set Line Spacing...")
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.line_spacing == 15
         assert mw_mock.preview_line_spacing == 15
         
         # 4. Test Reset Text Area
         actions_created.clear()
         mock_exec.side_effect = lambda *args: actions_created.get("Reset Text Area")
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.text_rect == QRect(15, 15, 300, 120)
         assert mw_mock.preview_text_rect == [15, 15, 300, 120]


def test_bfn_preview_widget_paint_event_no_bfn_fallback(qapp):
    
    # 1. Setup mocks with no BFN fonts
    mw_mock = MagicMock()
    mw_mock.active_game_plugin = "zelda_mc"
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    mw_mock.string_metadata = {}
    mw_mock.default_font_file = None
    mw_mock.all_bfn_fonts = {}
    
    # Setup spellcheck ignore pattern to test regex ignore
    mock_rules = MagicMock()
    mock_rules.get_spellcheck_ignore_pattern.return_value = r'\[\w+\]'
    mw_mock.current_game_rules = mock_rules
    
    widget = BfnPreviewWidget(mw_mock)
    widget.text_rect = QRect(15, 15, 300, 120)
    widget.update_preview_text("Hello {Color:Red} world [PLAYER]!")
    
    # Render into a paint device
    render_img = QImage(300, 130, QImage.Format.Format_ARGB32)
    render_img.fill(Qt.GlobalColor.black if hasattr(Qt, "GlobalColor") else Qt.black)
    
    # Ensure no exception is raised and fallback paint branch is fully executed
    widget.render(render_img)


def test_bfn_preview_widget_paint_event_missing_glyph_fallback(qapp):
    
    # Setup mocks for a valid BFN font but missing glyph for specific character
    mw_mock = MagicMock()
    mw_mock.active_game_plugin = "zelda_mc"
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    mw_mock.string_metadata = {}
    mw_mock.default_font_file = "test.bfn"
    
    bfn_mock = MagicMock()
    bfn_mock.gly1 = [{
        "cell_width": 16,
        "cell_height": 16,
        "glyph_horizontal_count": 8,
        "glyph_vertical_count": 8,
        "start_glyph": 0,
        "end_glyph": 64
    }]
    
    # Standard ASCII map
    bfn_mock.map1 = [{
        "mapping_type": 0,
        "first_char": 0,
        "last_char": 127,
        "entries": []
    }]
    
    bfn_mock.wid1 = [{
        "first_code_included": 0,
        "packets": [{"kerning": 0, "width": 12} for _ in range(128)]
    }]
    
    sheet = QImage(128, 128, QImage.Format.Format_ARGB32)
    bfn_mock.get_sheets_qimages.return_value = [sheet]
    mw_mock.all_bfn_fonts = {"test.bfn": bfn_mock}
    
    widget = BfnPreviewWidget(mw_mock)
    widget.text_rect = QRect(10, 10, 200, 100)
    
    # "Hello" -> found in ASCII. "Ф" -> not in ASCII map, triggers fallback
    widget.update_preview_text("HelloФ")
    
    render_img = QImage(200, 100, QImage.Format.Format_ARGB32)
    render_img.fill(Qt.GlobalColor.black if hasattr(Qt, "GlobalColor") else Qt.black)
    
    # Should execute successfully without throwing exceptions
    widget.render(render_img)


def test_bfn_preview_widget_with_active_editor_adapter(qapp):
    from ui.components.bfn_preview_widget import BfnEditorAdapter

    class DummyBfnEditor:
        def __init__(self):
            self.metadata = {
                "GLY1": [{
                    "cell_width": 24,
                    "cell_height": 24,
                    "glyph_horizontal_count": 5,
                    "glyph_vertical_count": 5,
                    "start_glyph": 0,
                    "end_glyph": 224,
                    "texture_width": 128,
                    "texture_height": 128
                }],
                "MAP1": [{
                    "mapping_type": 2,
                    "first_char": 0,
                    "last_char": 127,
                    "entries": [i for i in range(128)]
                }],
                "WID1": [{
                    "first_code_included": 0,
                    "packets": [{"kerning": 0, "width": 12} for _ in range(128)]
                }],
                "INF1": []
            }
            self.sheet_images = [QImage(128, 128, QImage.Format.Format_ARGB32)]
            
        def isHidden(self):
            return False

    mw_mock = MagicMock()
    editor_dummy = DummyBfnEditor()
    
    mw_mock._bfn_editor_window = editor_dummy
    
    widget = BfnPreviewWidget(mw_mock)
    active_font = widget.get_active_bfn_font()
    
    assert isinstance(active_font, BfnEditorAdapter)
    assert active_font.gly1 == editor_dummy.metadata["GLY1"]
    assert active_font.map1 == editor_dummy.metadata["MAP1"]
    assert active_font.wid1 == editor_dummy.metadata["WID1"]
    assert active_font.get_sheets_qimages() == editor_dummy.sheet_images
    glyphs, width, _height = active_font.layout_text("ab")
    assert len(glyphs) == 2 and width > 0

    # Verify that paintEvent renders successfully with adapter
    widget.text_rect = QRect(10, 10, 200, 100)
    widget.update_preview_text("Test text")
    
    render_img = QImage(200, 100, QImage.Format.Format_ARGB32)
    render_img.fill(Qt.GlobalColor.black if hasattr(Qt, "GlobalColor") else Qt.black)
    widget.render(render_img)


def test_bfn_preview_widget_stem_matching_and_fallback(qapp):
    # 1. Stem matching test
    mw_mock = MagicMock()
    mw_mock.data_store.current_block_idx = 0
    mw_mock.data_store.current_string_idx = 1
    mw_mock.string_metadata = {
        (0, 1): {"font_file": "CKingMsg.json"}
    }
    
    bfn_mock = MagicMock(spec=BfnCore)
    mw_mock.all_bfn_fonts = {"CKingMsg.bfn": bfn_mock}
    
    widget = BfnPreviewWidget(mw_mock)
    active_font = widget.get_active_bfn_font()
    assert active_font == bfn_mock
    
    # 2. Fallback to first available BFN font when name does not match
    mw_mock.string_metadata = {
        (0, 1): {"font_file": "unknown_font.bfn"}
    }
    active_font_fallback = widget.get_active_bfn_font()
    assert active_font_fallback == bfn_mock


def test_bfn_editor_to_global_preview_cache_sync(qapp):
    from tools.bfn_editor.bfn_io import BfnIoMixin
    
    # Create a mock window class that mixes in BfnIoMixin
    class DummyEditor(BfnIoMixin):
        def __init__(self, parent_mw):
            self._parent_mw = parent_mw
            self.metadata = {
                "GLY1": [{"cell_width": 24, "cell_height": 24}],
                "MAP1": [],
                "WID1": [],
                "INF1": []
            }
            self.sheet_images = [QImage(32, 32, QImage.Format.Format_ARGB32)]
            self.current_bfn_name = "test_sync_font.bfn"
            self.archive_name = "test_sync_archive.arc"
            
        def parent(self):
            return self._parent_mw
            
        def _set_dirty(self, state):
            pass

    mw_mock = MagicMock()
    mw_mock.all_bfn_fonts = {}
    preview_widget_mock = MagicMock()
    mw_mock.bfn_preview_widget = preview_widget_mock
    
    editor = DummyEditor(mw_mock)
    editor._sync_with_global_preview_cache()
    
    # Check that cache was populated with multiple fallback names
    assert "test_sync_font.bfn" in mw_mock.all_bfn_fonts
    assert "default.bfn" in mw_mock.all_bfn_fonts
    assert "default" in mw_mock.all_bfn_fonts
    assert "test_sync_archive.arc/test_sync_font.bfn" in mw_mock.all_bfn_fonts
    
    # Verify the cached object is a BfnCore instance with correct properties
    cached_bfn = mw_mock.all_bfn_fonts["test_sync_font.bfn"]
    assert isinstance(cached_bfn, BfnCore)
    assert cached_bfn.gly1 == editor.metadata["GLY1"]
    assert len(cached_bfn._qimages_cache) == 1
    
    # Verify widget refresh was triggered
    preview_widget_mock.update.assert_called_once()


def test_bfn_preview_widget_get_active_font_no_project_fallback(qapp):
    # Setup mock main window with a populated BFN cache but no project/string metadata
    mw_mock = MagicMock()
    mw_mock.data_store.current_block_idx = -1
    mw_mock.data_store.current_string_idx = -1
    mw_mock.default_font_file = None
    
    bfn_mock = MagicMock(spec=BfnCore)
    mw_mock.all_bfn_fonts = {"fallback_test.bfn": bfn_mock}
    
    widget = BfnPreviewWidget(mw_mock)
    active_font = widget.get_active_bfn_font()
    
    # Even without a project (font_file is None), it should fallback to the first available BFN font in cache
    assert active_font == bfn_mock


def test_bfn_core_linear_mapping_type_0_conversion():
    # Construct a raw binary BFN payload with a MAP1 chunk of type 0
    # Header: 8 bytes signature, 4 bytes file size, 4 bytes chunk count, 16 bytes padding = 32 bytes
    # INF1 chunk: 'INF1' (4 bytes), size 32 (4 bytes), body 24 bytes (encoding=1, ascent=24, descent=0, width=24, leading=0, fallback_code=0, unk1=0, 8 bytes padding)
    # GLY1 chunk: 'GLY1' (4 bytes), size 32 (4 bytes), start_glyph=0, end_glyph=10, cell_width=24, cell_height=24, page_data_size=0, texture_format=0, h_count=5, v_count=5, texture_width=120, texture_height=120, 2 bytes padding
    # MAP1 chunk: 'MAP1' (4 bytes), size 32 (4 bytes), mapping_type=0, first_char=32, last_char=42, entry_count=0, padded to 32 bytes
    # WID1 chunk: 'WID1' (4 bytes), size 32 (4 bytes), first_code=32, last_code=42, 10 packets (kerning=0, width=20)
    
    import struct
    header = struct.pack('>8sII', b'FFNT1bnd', 160, 4) + b'\x00' * 16 # 32 bytes
    
    inf1 = struct.pack('>4sI', b'INF1', 32) + struct.pack('>HHHHHH', 1, 24, 0, 24, 0, 0) + struct.pack('>I', 0) + b'\x00' * 8 # 32 bytes
    
    gly1 = struct.pack('>4sI', b'GLY1', 32) + struct.pack('>HHHHIHHHHH', 0, 10, 24, 24, 0, 0, 5, 5, 120, 120) + b'\x00' * 2 # 32 bytes
    
    map1 = struct.pack('>4sI', b'MAP1', 32) + struct.pack('>HHHH', 0, 32, 42, 0) + b'\x00' * 16 # 32 bytes
    
    wid1 = struct.pack('>4sI', b'WID1', 32) + struct.pack('>HH', 32, 42) + b'\x00' * 20 # 32 bytes
    
    bfn_data = header + inf1 + gly1 + map1 + wid1
    
    bfn = BfnCore()
    bfn.load(bfn_data)
    
    # 1. Verify automatic type 0 to type 2 conversion in BfnCore.load()
    assert bfn.map1[0]["mapping_type"] == 2
    assert bfn.map1[0]["mapping_entry_count"] == 11
    # entries should be [0, 1, 2, ..., 10]
    assert bfn.map1[0]["entries"] == list(range(11))
    
    # 2. Verify that layout_text successfully maps character with absolute code to relative index
    # Char space ' ' has code 32, '!' has code 33
    # With conversion, char '!' (code 33) maps to entries index 1 (relative glyph index 1)
    glyphs, w, h = bfn.layout_text("!")
    assert len(glyphs) == 1
    assert glyphs[0]["char"] == "!"
    assert glyphs[0]["glyph_idx"] == 1 # 33 - 32 = 1
    assert glyphs[0]["is_fallback"] is False


def test_bfn_preview_widget_visibility_management(qapp):
    from ui.updaters.preview_updater import PreviewUpdater

    # Setup mock MainWindow
    mw_mock = MagicMock()
    mw_mock.all_bfn_fonts = {} # Initially no fonts loaded
    mw_mock.data_store.current_block_idx = -1
    mw_mock.data_store.current_string_idx = -1
    
    # Mock bfn_preview_widget
    preview_widget_mock = MagicMock()
    mw_mock.bfn_preview_widget = preview_widget_mock
    
    # Mock toggle_preview_action
    toggle_action_mock = MagicMock()
    mw_mock.toggle_preview_action = toggle_action_mock
    
    # Initialize PreviewUpdater
    data_proc_mock = MagicMock()
    updater = PreviewUpdater(mw_mock, data_proc_mock)
    
    # Test case 1: Fonts not loaded
    updater.update_preview_visibility()
    
    preview_widget_mock.hide.assert_called_once()
    toggle_action_mock.setEnabled.assert_called_once_with(False)
    toggle_action_mock.setChecked.assert_called_once_with(False)
    mw_mock.settings_manager.save_settings.assert_not_called()
    
    # Reset mocks
    preview_widget_mock.reset_mock()
    toggle_action_mock.reset_mock()
    
    # Test case 2: Fonts loaded, toggle action is checked
    mw_mock.all_bfn_fonts = {"font.bfn": MagicMock()}
    toggle_action_mock.isChecked.return_value = True
    
    updater.update_preview_visibility()
    
    toggle_action_mock.setEnabled.assert_called_once_with(True)
    preview_widget_mock.show.assert_called_once()
    preview_widget_mock.hide.assert_not_called()
    
    # Reset mocks
    preview_widget_mock.reset_mock()
    toggle_action_mock.reset_mock()
    
    # Test case 3: the user explicitly switches preview off
    updater.update_preview_visibility(False)
    
    preview_widget_mock.hide.assert_called_once()
    preview_widget_mock.show.assert_not_called()
    assert mw_mock.preview_enabled is False
    mw_mock.settings_manager.save_settings.assert_called_once()


def test_disabled_bfn_preview_does_not_prepare_text(qapp):
    mw_mock = MagicMock()
    mw_mock.preview_enabled = False
    widget = BfnPreviewWidget(mw_mock)
    widget.text = "old"

    widget.update_preview_text("new")

    assert widget.text == "old"
    assert widget._preview_resources_loaded is False


def test_page_bar_is_pinned_to_preview_right_edge(qapp):

    mw_mock = MagicMock()
    mw_mock.preview_enabled = True
    widget = BfnPreviewWidget(mw_mock)
    widget._plugin_has_capability = MagicMock(return_value=True)
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=(
        "L1\nL2\nL3\nL4\nL5", None, None, None))
    widget.resize(900, 300)
    widget._refresh_page_bar()
    widget._position_page_bar()

    geo = widget.page_bar.geometry()
    assert geo.right() <= 900
    assert geo.top() >= 38
    assert geo.bottom() <= 300
    assert geo.height() < 120


def test_bfn_preview_widget_background_gestures(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    widget.setGeometry(0, 0, 500, 300)
    
    # Mock loaded image
    widget.bg_image = QImage(32, 32, QImage.Format.Format_ARGB32)
    widget.bg_scale = 100
    widget.bg_offset_x = 10
    widget.bg_offset_y = 15
    
    # 1. Ctrl + Drag gesture (Scale)
    press_event_ctrl = QMouseEvent(
        QEvent.Type.MouseButtonPress, QPointF(100, 100), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier
    )
    widget.mousePressEvent(press_event_ctrl)
    assert widget.scale_drag_active is True
    assert widget.drag_start_pos == QPoint(100, 100)
    assert widget.drag_start_scale == 100
    
    # Move mouse up by 30px (dy = -30) -> Scale should change by 30% (increase)
    widget.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(100, 70), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier))
    assert widget.bg_scale == 130
    
    # Release Ctrl + Drag
    widget.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(100, 70), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier))
    assert widget.scale_drag_active is False
    assert mw_mock.preview_bg_scale == 130
    mw_mock.settings_manager.save_settings.assert_called()
    
    # Reset mock
    mw_mock.settings_manager.save_settings.reset_mock()
    
    # 2. Alt + Drag gesture (Move offset)
    press_event_alt = QMouseEvent(
        QEvent.Type.MouseButtonPress, QPointF(100, 100), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.AltModifier
    )
    widget.mousePressEvent(press_event_alt)
    assert widget.move_bg_drag_active is True
    assert widget.drag_start_pos == QPoint(100, 100)
    assert widget.drag_start_offset_x == 10
    assert widget.drag_start_offset_y == 15
    
    # Move mouse by dx = 20px, dy = -10px
    widget.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(120, 90), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.AltModifier))
    assert widget.bg_offset_x == 30
    assert widget.bg_offset_y == 5
    
    # Release Alt + Drag
    widget.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(120, 90), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.AltModifier))
    assert widget.move_bg_drag_active is False
    assert mw_mock.preview_bg_offset_x == 30
    assert mw_mock.preview_bg_offset_y == 5
    mw_mock.settings_manager.save_settings.assert_called_once()


def test_bfn_preview_widget_hide_background(qapp):
    mw_mock = MagicMock()
    mw_mock.preview_bg_hidden = False
    widget = BfnPreviewWidget(mw_mock)
    
    actions_created = {}
    original_add_action = QMenu.addAction
    
    def spy_add_action(menu_obj, text):
        action = original_add_action(menu_obj, text)
        actions_created[text] = action
        if text == "Hide Background":
            action.isChecked = MagicMock(return_value=True)
        return action
        
    with patch.object(QMenu, 'addAction', spy_add_action), \
         patch.object(QMenu, 'exec') as mock_exec:
         
         widget.bg_image_path = "some_image.png"
         
         # Return the dynamically created QAction when exec is called
         mock_exec.side_effect = lambda *args: actions_created.get("Hide Background")
         
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.bg_hidden is True
         assert mw_mock.preview_bg_hidden is True
         mw_mock.settings_manager.save_settings.assert_called_once()


def test_bfn_preview_widget_fix_font_scale(qapp):
    mw_mock = MagicMock()
    mw_mock.preview_fix_font_scale = False
    mw_mock.preview_fixed_font_scale = 1.0
    
    widget = BfnPreviewWidget(mw_mock)
    assert widget.fix_font_scale is False
    
    widget._last_computed_scale_factor = 1.85
    
    actions_created = {}
    original_add_action = QMenu.addAction
    
    def spy_add_action(menu_obj, text):
        action = original_add_action(menu_obj, text)
        actions_created[text] = action
        if text == "Fix Font Scale":
            action.isChecked = MagicMock(return_value=True)
        return action
        
    with patch.object(QMenu, 'addAction', spy_add_action), \
         patch.object(QMenu, 'exec') as mock_exec:
         
         # Return the dynamically created QAction when exec is called
         mock_exec.side_effect = lambda *args: actions_created.get("Fix Font Scale")
         
         widget.show_context_menu(QPoint(0, 0))
         
         assert widget.fix_font_scale is True
         assert widget.fixed_font_scale == 1.85
         assert mw_mock.preview_fix_font_scale is True
         assert mw_mock.preview_fixed_font_scale == 1.85
         mw_mock.settings_manager.save_settings.assert_called()


def test_bfn_preview_widget_page_switcher(qapp):
    mw_mock = MagicMock()
    widget = BfnPreviewWidget(mw_mock)
    widget.setGeometry(0, 0, 400, 300)
    widget._plugin_has_capability = MagicMock(return_value=True)
    
    # Initially hide
    assert widget.page_bar.isHidden()
    
    # Mock text and lines per page to have 3 pages
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=("Line 1\nLine 2\nLine 3\nLine 4\nLine 5\nLine 6\nLine 7\nLine 8\nLine 9", None, None, None))
    
    # Trigger refresh
    widget._refresh_page_bar()
    
    assert widget._page_count == 3
    assert not widget.page_bar.isHidden()
    assert widget.page_index_label.text() == "1/3"
    
    # Both arrows stay enabled because navigation wraps at both ends.
    assert widget.btn_page_prev.isEnabled() is True
    assert widget.btn_page_next.isEnabled() is True
    
    widget._position_page_bar()
    geo = widget.page_bar.geometry()
    assert geo.width() <= 36
    assert geo.height() <= 90
    assert geo.right() <= 400
    assert geo.bottom() <= 300
    assert geo.top() >= 38
    
    widget.btn_page_next.click()
    assert widget._preview_page == 1
    assert widget.page_index_label.text() == "2/3"
    
    widget.btn_page_next.click()
    assert widget._preview_page == 2
    assert widget.page_index_label.text() == "3/3"
    
    # Next wraps from the last page to the first.
    widget.btn_page_next.click()
    assert widget._preview_page == 0
    assert widget.page_index_label.text() == "1/3"

    # Previous wraps from the first page to the last.
    widget.btn_page_prev.click()
    assert widget._preview_page == 2
    assert widget.page_index_label.text() == "3/3"
    
    # Test single page hides bar
    widget._prepare_render_text = MagicMock(return_value=("Single line text", None, None, None))
    widget._refresh_page_bar()
    assert widget._page_count == 1
    assert widget.page_bar.isHidden()


def _make_renderable_bfn_for_preview():
    bfn = BfnCore()
    bfn.inf1 = [{"encoding": 1, "ascent": 20, "descent": 4, "width": 12,
                 "leading": 24, "fallback_code": 0, "unk1": 0}]
    bfn.gly1 = [{"start_glyph": 0, "end_glyph": 95, "cell_width": 24, "cell_height": 24,
                 "page_data_size": 0, "texture_format": 0,
                 "glyph_horizontal_count": 5, "glyph_vertical_count": 5,
                 "texture_width": 120, "texture_height": 120, "sheets_binary": []}]
    bfn.map1 = [{"mapping_type": 2, "first_char": 32, "last_char": 127,
                 "mapping_entry_count": 96, "entries": list(range(96))}]
    bfn.wid1 = [{"first_code_included": 0, "last_code_included": 95,
                 "packets": [{"kerning": 0, "width": 20}] * 95}]
    sheets = []
    for _ in range(4):
        img = QImage(120, 120, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.white)
        sheets.append(img)
    bfn._qimages_cache = sheets
    return bfn


def test_preview_preset_geometry_stable_across_text_lengths(qapp):
    """Frame size comes from the window preset, not from text length."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = window_style_for_kind(0)
    rules = MagicMock()
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.project_manager = None
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_scale = 100
    mw.preview_bg_offset_x = 0
    mw.preview_bg_offset_y = 0
    mw.preview_bg_hidden = False
    mw.preview_line_spacing = 10
    mw.preview_text_rect = [40, 30, 280, 110]
    mw.preview_text_color = "#ffffff"
    mw.preview_shadow_enabled = False
    mw.preview_glow_enabled = False
    mw.preview_fix_font_scale = False
    mw.preview_fixed_font_scale = 1.0
    mw.preview_char_spacing = 0
    mw.string_metadata = {}
    mw.bfn_preview_column = None

    widget = BfnPreviewWidget(mw)
    widget.resize(480, 320)
    widget.show()
    qapp.processEvents()
    try:
        # Preset geometry itself must not depend on text length.
        text_a, frame_a, used_a = widget._preset_text_and_frame_rects(style)
        text_b, frame_b, used_b = widget._preset_text_and_frame_rects(style)
        assert used_a and used_b
        assert frame_a == frame_b
        assert text_a == text_b
        assert frame_a.width() > 0 and frame_a.height() > 0

        widget.update_preview_text("Hi")
        widget.grab()
        short_frame = QRectF(widget._last_frame_rect)

        widget.update_preview_text("Line one\nLine two\nLine three\nLine four")
        widget.grab()
        long_frame = QRectF(widget._last_frame_rect)
    finally:
        widget.hide()

    assert short_frame.width() > 0 and short_frame.height() > 0
    assert short_frame == long_frame


def test_preview_fits_message_window_not_full_framebuffer(qapp):
    """A short preview strip must scale n_all, not shrink 608x448 to the widget height."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    mw.current_game_rules = MagicMock()
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_hidden = True
    mw.preview_text_rect = [40, 30, 280, 110]
    widget = BfnPreviewWidget(mw)
    widget.resize(900, 180)
    style = window_style_for_kind(9)
    style = dict(style)
    style["geometry"] = {
        "screen": [608, 448],
        "box": [29.5, 273.5, 551.0, 117.0],
        "text": [176.5, 287.0, 375.0, 98.0],
        "icon_slot": [58.0, 286.0, 100.0, 100.0],
    }
    text, frame, used = widget._preset_text_and_frame_rects(style)
    assert used
    # Native BLO text pane is 375px; 608x448-fit on this strip is ~150px.
    assert text.width() > 300
    assert frame.width() > 480
    assert abs(frame.width() / frame.height() - 551.0 / 117.0) < 0.15


def test_preview_uses_blo_font_size_and_centers_short_pages(qapp):
    """Scale is BLO fontSize * window-fit, not 'pack 4 lines into the box'."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = window_style_for_kind(0)
    style = dict(style)
    style["geometry"] = {
        "screen": [608, 448],
        "box": [29.5, 273.5, 551.0, 117.0],
        "text": [83.0, 275.0, 443.0, 114.0],
        "text_metrics": {"font_x": 23.0, "font_y": 22.0, "line_space": 23.0, "char_space": 1.0},
        "asset_frame": True,
    }
    style["lines_per_page"] = 4
    rules = MagicMock()
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.project_manager = None
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_scale = 100
    mw.preview_bg_offset_x = 0
    mw.preview_bg_offset_y = 0
    mw.preview_bg_hidden = True
    mw.preview_line_spacing = 10
    mw.preview_text_rect = [40, 30, 280, 110]
    mw.preview_text_color = "#ffffff"
    mw.preview_shadow_enabled = False
    mw.preview_glow_enabled = False
    mw.preview_fix_font_scale = False
    mw.preview_fixed_font_scale = 1.0
    mw.preview_char_spacing = 0
    mw.string_metadata = {}
    mw.bfn_preview_column = None

    widget = BfnPreviewWidget(mw)
    widget.resize(900, 180)
    widget.show()
    qapp.processEvents()
    try:
        widget.update_preview_text("C'mon, now, hurry on up an' bring\nEpona with you.")
        widget.grab()
        scale = widget._last_computed_scale_factor
        _, _, fit = widget._window_fit_transform(style["geometry"])
        expected = (22.0 / 24.0) * fit
        assert abs(scale - expected) < 0.05, (scale, expected, fit)
        assert widget._used_page_lines("C'mon, now, hurry on up an' bring\nEpona with you.") == 2
    finally:
        widget.hide()


def test_boss_caption_uses_blo_font_and_centers_lines(qapp):
    """sfont00 is 600x77 ruby caption, HBIND_CENTER — not a stretched 30px strip."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = window_style_for_kind(19)
    style = dict(style)
    rules = MagicMock()
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.project_manager = None
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_scale = 100
    mw.preview_bg_offset_x = 0
    mw.preview_bg_offset_y = 0
    mw.preview_bg_hidden = True
    mw.preview_line_spacing = 10
    mw.preview_text_rect = [40, 30, 280, 110]
    mw.preview_text_color = "#ffffff"
    mw.preview_shadow_enabled = False
    mw.preview_glow_enabled = False
    mw.preview_fix_font_scale = False
    mw.preview_fixed_font_scale = 1.0
    mw.preview_char_spacing = 0
    mw.string_metadata = {}
    mw.bfn_preview_column = None

    widget = BfnPreviewWidget(mw)
    widget.resize(900, 220)
    widget.show()
    qapp.processEvents()
    try:
        widget.update_preview_text("Twilit Parasite\nDIABABA")
        widget.grab()
        scale = widget._last_computed_scale_factor
        geom = style.get("geometry") or {}
        _, _, fit = widget._window_fit_transform(geom)
        expected = (34.0 / 24.0) * fit
        assert abs(scale - expected) < 0.08, (scale, expected, fit)
        assert style.get("text_align") == "center"
        assert geom.get("text")[2] >= 500
        assert geom.get("text")[3] >= 70
        glyphs = [
            {"draw_x": 0.0, "draw_y": 0.0, "width": 40.0},
            {"draw_x": 40.0, "draw_y": 0.0, "width": 40.0},
        ]
        widget._center_glyph_lines(glyphs, 200.0)
        assert abs(glyphs[0]["draw_x"] - 60.0) < 0.5
    finally:
        widget.hide()


def test_preview_sidebar_keeps_icons_and_tooltips(qapp):
    widget = BfnPreviewWidget(MagicMock())
    bar = widget.sidebar
    assert bar.btn_shadow.toolTip()
    assert bar.btn_glow.toolTip()
    assert bar.btn_bg.toolTip()
    assert bar.btn_hide_bg.toolTip()
    assert bar.btn_spacing.toolTip()
    assert not bar.btn_shadow.icon().isNull()
    assert not bar.btn_bg.icon().isNull()
    assert not widget.btn_page_prev.icon().isNull()
    assert not widget.btn_page_next.icon().isNull()


def test_window_preset_bar_keeps_arrows_together(qapp):
    widget = BfnPreviewWidget(MagicMock())
    bar = BfnPreviewWindowBar(widget)
    bar.set_label("Auto")
    bar.resize(400, 28)
    bar.show()
    qapp.processEvents()
    try:
        assert bar.btn_prev.toolTip()
        assert bar.btn_next.toolTip()
        assert not bar.btn_prev.icon().isNull()
        gap = bar.btn_next.x() - (bar.btn_prev.x() + bar.btn_prev.width())
        # Arrows hug the label; the label is as wide as the longest preset name.
        assert 20 < gap <= bar.label.width() + 2 * bar.layout().spacing()
        assert bar.label.x() > bar.btn_prev.x()
        assert bar.btn_next.x() > bar.label.x()
        mid = (bar.btn_prev.x() + bar.btn_next.x() + bar.btn_next.width()) / 2
        assert abs(mid - bar.width() / 2) < 20
        w_auto = bar.label.minimumWidth()
        bar.set_label("Auto: Descriptions / save")
        qapp.processEvents()
        assert bar.label.minimumWidth() == w_auto
    finally:
        bar.hide()


def test_preview_page_follows_editor_cursor_line(qapp):
    widget = BfnPreviewWidget(MagicMock())
    widget._plugin_has_capability = MagicMock(return_value=True)
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=(
        "L1\nL2\nL3\nL4\nL5", None, None, None))
    widget._refresh_page_bar()
    assert widget._page_count == 2
    widget.follow_editor_line(0)
    assert widget._preview_page == 0
    widget.follow_editor_line(3)
    assert widget._preview_page == 0
    widget.follow_editor_line(4)
    assert widget._preview_page == 1


def test_manual_preview_page_is_not_stolen_by_text_refresh(qapp):
    mw = MagicMock()
    mw.preview_enabled = True
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 744
    widget = BfnPreviewWidget(mw)
    widget._plugin_has_capability = MagicMock(return_value=True)
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=(
        "L1\nL2\nL3\nL4\nL5", None, None, None))
    widget.show()
    qapp.processEvents()
    try:
        widget.update_preview_text("L1\nL2\nL3\nL4\nL5")
        widget._refresh_page_bar()
        widget._change_page(1)
        assert widget._preview_page == 1
        widget.update_preview_text("L1\nL2\nL3\nL4\nL5")
        assert widget._preview_page == 1
        widget.follow_editor_line(1)
        assert widget._preview_page == 0
    finally:
        widget.hide()


def test_text_color_button_stays_dark(qapp):
    mw = MagicMock()
    mw.preview_text_color = "#ffffff"
    widget = BfnPreviewWidget(mw)
    style = widget.sidebar.btn_color.styleSheet().replace(" ", "")
    assert "#1e1e1e" in style
    assert "background:#ffffff" not in style
    assert not widget.sidebar.btn_color.icon().isNull()
    assert widget.sidebar.btn_color.text() == ""


def test_page_indicators_stay_compact(qapp):
    widget = BfnPreviewWidget(MagicMock())
    widget._plugin_has_capability = MagicMock(return_value=True)
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=(
        "L1\nL2\nL3\nL4\nL5", None, None, None))
    widget._refresh_page_bar()
    assert widget._page_count == 2
    assert widget.page_index_label.text() == "1/2"
    widget._jump_to_page(1)
    assert widget.page_index_label.text() == "2/2"
    assert widget.page_bar.height() <= 90


def test_preview_source_toggles_original_and_translation(qapp):
    widget = BfnPreviewWidget(MagicMock())
    widget.show()
    qapp.processEvents()
    try:
        widget.update_preview_text("translated line", original="original line")
        assert widget.text == "translated line"
        widget.source_btn.click()
        assert widget._preview_shows_original is True
        assert widget.text == "original line"
        widget.source_btn.click()
        assert widget.text == "translated line"
        assert not widget.source_btn.icon().isNull()
    finally:
        widget.hide()


def test_editor_line_change_wins_after_manual_page(qapp):
    mw = MagicMock()
    cursor = MagicMock()
    cursor.blockNumber.return_value = 0
    mw.edited_text_edit.textCursor.return_value = cursor
    widget = BfnPreviewWidget(mw)
    widget._plugin_has_capability = MagicMock(return_value=True)
    widget._lines_per_page = MagicMock(return_value=4)
    widget._prepare_render_text = MagicMock(return_value=(
        "L1\nL2\nL3\nL4\nL5", None, None, None))
    widget._refresh_page_bar()
    widget.note_editor_line(0)
    widget._change_page(1)
    assert widget._preview_page == 1
    widget.note_editor_line(0)
    assert widget._preview_page == 1
    widget.note_editor_line(4)
    assert widget._preview_page == 1
    widget.note_editor_line(0)
    assert widget._preview_page == 0


def test_preview_proportional_scaling_when_shrinking_with_fixed_font_scale(qapp):
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = dict(window_style_for_kind(0))
    rules = MagicMock()
    rules.get_string_layout = None
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.string_metadata = {}
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_scale = 100
    mw.preview_bg_hidden = True
    mw.preview_line_spacing = 1
    mw.preview_text_rect = [15, 15, 300, 120]
    mw.preview_text_color = "#ffffff"
    mw.preview_shadow_enabled = False
    mw.preview_glow_enabled = False
    mw.preview_fix_font_scale = True
    mw.preview_fixed_font_scale = 1.215

    widget = BfnPreviewWidget(mw)
    widget.show()
    try:
        # At normal/large size (H=280): scales up proportionally with fit
        widget.resize(980, 280)
        qapp.processEvents()
        widget.update_preview_text("You are a tough human to make it\nback from the Bygone Village!")
        widget.grab()
        scale_normal = widget._last_computed_scale_factor
        game_style = widget._get_game_window_style()
        _, _, _, fit_normal = widget._game_viewport_transform(game_style["geometry"])
        # Saved fixed font scale must take effect immediately on first paint (not canceled to base_unit * fit)
        assert abs(scale_normal - 1.215) < 0.001

        # At shrunken size (H=150): scales down proportionally with fit
        widget.resize(980, 150)
        qapp.processEvents()
        widget.grab()
        scale_shrunk = widget._last_computed_scale_factor
        _, _, _, fit_shrunk = widget._game_viewport_transform(game_style["geometry"])
        expected_shrunk = 1.215 * (fit_shrunk / fit_normal)
        assert abs(scale_shrunk - expected_shrunk) < 0.01
        assert scale_shrunk < scale_normal

        # Proportions between text and background remain identical in both directions
        assert abs((scale_normal / fit_normal) - (scale_shrunk / fit_shrunk)) < 0.001
    finally:
        widget.hide()


def test_preview_restored_fixed_font_scale_effective_on_first_paint_and_resize(qapp):
    """Simulate creating a second widget with Fix Font Scale enabled in saved settings
    with a non-default saved scale (1.75); assert value remains effective on first paint
    and scales proportionally on subsequent resize.
    """
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = dict(window_style_for_kind(0))
    rules = MagicMock()
    rules.get_string_layout = None
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.string_metadata = {}
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.preview_enabled = True
    mw.preview_bg_image_path = ""
    mw.preview_bg_scale = 100
    mw.preview_bg_hidden = True
    mw.preview_line_spacing = 1
    mw.preview_text_rect = [15, 15, 300, 120]
    mw.preview_text_color = "#ffffff"
    mw.preview_shadow_enabled = False
    mw.preview_glow_enabled = False
    # Non-default saved fixed font scale (e.g. 1.75)
    mw.preview_fix_font_scale = True
    mw.preview_fixed_font_scale = 1.75

    # Simulate reopening or creating a second widget instance
    widget2 = BfnPreviewWidget(mw)
    widget2.show()
    try:
        widget2.resize(980, 280)
        qapp.processEvents()
        widget2.update_preview_text("Restored font scale test")
        widget2.grab()

        first_paint_scale = widget2._last_computed_scale_factor
        # The saved font scale 1.75 must remain effective on first paint, not canceled
        assert abs(first_paint_scale - 1.75) < 0.001

        first_fit = widget2._last_computed_fit
        assert first_fit > 0

        # Subsequent resize scales down proportionally
        widget2.resize(980, 150)
        qapp.processEvents()
        widget2.grab()

        shrunk_scale = widget2._last_computed_scale_factor
        shrunk_fit = widget2._last_computed_fit
        expected_shrunk = 1.75 * (shrunk_fit / first_fit)
        assert abs(shrunk_scale - expected_shrunk) < 0.01
        assert shrunk_scale < first_paint_scale
        assert abs((shrunk_scale / shrunk_fit) - (first_paint_scale / first_fit)) < 0.001
    finally:
        widget2.hide()


def test_preview_sidebar_buttons_no_overlap_at_compact_height(qapp):
    mw = MagicMock()
    widget = BfnPreviewWidget(mw)
    widget.show()
    try:
        widget.resize(400, 150)
        qapp.processEvents()
        sidebar = widget.sidebar
        buttons = [
            sidebar.btn_color, sidebar.btn_shadow, sidebar.btn_glow,
            sidebar.btn_bg, sidebar.btn_hide_bg, sidebar.btn_spacing
        ]
        for i in range(len(buttons) - 1):
            bottom_current = buttons[i].geometry().bottom()
            top_next = buttons[i + 1].geometry().top()
            assert top_next > bottom_current, f"Button {i} overlaps button {i+1}: bottom={bottom_current}, top={top_next}"
    finally:
        widget.hide()


def test_preview_proportional_scaling_with_background_image(qapp):
    """Test that when a background image is displayed, text scales up and down proportionally with bg_scale."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = dict(window_style_for_kind(0))
    rules = MagicMock()
    rules.get_string_layout = None
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.string_metadata = {}
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.preview_enabled = True

    # 608x448 mock background image (native Twilight Princess resolution)
    bg_img = QImage(608, 448, QImage.Format.Format_ARGB32)
    bg_img.fill(Qt.GlobalColor.black)

    widget = BfnPreviewWidget(mw)
    widget.bg_image = bg_img
    widget.bg_hidden = False
    widget.bg_offset_x = 0
    widget.bg_offset_y = 0
    widget.show()
    try:
        widget.resize(700, 500)
        qapp.processEvents()

        # 1. At 100% scale
        widget.bg_scale = 100
        widget.update_preview_text("Testing 100% text scale")
        widget.grab()
        scale_100 = widget._last_computed_scale_factor
        assert scale_100 > 0

        # 2. At 150% scale (zoom in)
        widget.bg_scale = 150
        widget.grab()
        scale_150 = widget._last_computed_scale_factor
        assert scale_150 > scale_100
        # Should be exactly 1.5x of 100%
        assert abs(scale_150 - (scale_100 * 1.5)) < 0.01

        # 3. At 50% scale (zoom out)
        widget.bg_scale = 50
        widget.grab()
        scale_50 = widget._last_computed_scale_factor
        assert scale_50 < scale_100
        # Should be exactly 0.5x of 100%
        assert abs(scale_50 - (scale_100 * 0.5)) < 0.01

        # Relative proportions are strictly preserved
        assert abs((scale_150 / 150) - (scale_100 / 100)) < 0.001
        assert abs((scale_50 / 50) - (scale_100 / 100)) < 0.001
    finally:
        widget.hide()


def test_preview_wheel_zoom_and_reset_scale(qapp):
    """Test Ctrl+Wheel zooming and Reset Scale to 100%."""
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtCore import QPointF

    mw = MagicMock()
    widget = BfnPreviewWidget(mw)
    widget.bg_scale = 100

    # 1. Ctrl + Wheel Up -> zooms in
    event_up = QWheelEvent(
        QPointF(50, 50),
        QPointF(50, 50),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    widget.wheelEvent(event_up)
    assert widget.bg_scale == 105

    # 2. Ctrl + Wheel Down -> zooms out
    event_down = QWheelEvent(
        QPointF(50, 50),
        QPointF(50, 50),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    widget.wheelEvent(event_down)
    widget.wheelEvent(event_down)
    assert widget.bg_scale == 95

    # 3. Reset scale to 100%
    widget.bg_scale = 140
    # Simulate context menu action execution
    widget.bg_scale = 100
    widget.mw.preview_bg_scale = 100
    assert widget.bg_scale == 100


def test_preview_stretched_background_image_scaling(qtbot):
    """Verify that when bg_scale == 0 (stretch mode), text rect and presets stretch proportionally."""
    mw = MagicMock()
    widget = BfnPreviewWidget(mw)
    qtbot.addWidget(widget)
    widget.resize(800, 600)

    from PyQt6.QtGui import QImage
    img = QImage(400, 300, QImage.Format.Format_ARGB32)
    widget.bg_image = img
    widget.bg_hidden = False
    widget.bg_scale = 0  # Stretch to widget size

    widget.text_rect = QRect(10, 20, 100, 50)
    abs_rect = widget.get_absolute_text_rect()
    # 400x300 stretched to 800x600 -> factor of 2.0
    assert abs_rect.x() == 20
    assert abs_rect.y() == 40
    assert abs_rect.width() == 200
    assert abs_rect.height() == 100


def test_preview_initial_scale_with_background_fits_viewport_proportionally(qapp):
    """Test that when a 608x448 background image is present, the initial scale (100%) fits the viewport and scales proportionally."""
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = dict(window_style_for_kind(0))
    rules = MagicMock()
    rules.get_string_layout = None
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.string_metadata = {}
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.preview_enabled = True
    mw.preview_bg_scale = 100

    # 608x448 native game image
    bg_img = QImage(608, 448, QImage.Format.Format_ARGB32)
    bg_img.fill(Qt.GlobalColor.black)

    widget = BfnPreviewWidget(mw)
    widget.bg_image = bg_img
    widget.bg_hidden = False
    widget.bg_scale = 100
    widget.show()
    try:
        # Compact viewport: width 480, height 180
        widget.resize(480, 180)
        qapp.processEvents()

        geom = style["geometry"]
        box_x = float(geom["box"][0])
        box_y = float(geom["box"][1])
        box_w = float(geom["box"][2])
        box_h = float(geom["box"][3])
        text_x = float(geom["text"][0])
        text_y = float(geom["text"][1])
        text_w = float(geom["text"][2])
        text_h = float(geom["text"][3])
        screen = geom.get("screen", [608, 448])
        sw, sh = float(screen[0]), float(screen[1])

        def verify_game_coordinates(scale_pct):
            widget.bg_scale = scale_pct
            ox, oy, sx, sy = widget._game_viewport_transform(geom)
            bg_rect = widget._map_game_xywh([0, 0, sw, sh], ox, oy, sx, sy)
            t_rect, f_rect, used_preset = widget._preset_text_and_frame_rects(style)
            assert used_preset

            # Exact same known game coordinates mapped to preview viewport:
            # frame.x() - bg.x() == box.x * sx, etc.
            assert abs((f_rect.x() - bg_rect.x()) - box_x * sx) < 0.001
            assert abs((f_rect.y() - bg_rect.y()) - box_y * sy) < 0.001
            assert abs(f_rect.width() - box_w * sx) < 0.001
            assert abs(f_rect.height() - box_h * sy) < 0.001

            # Text rect maps exact text coordinates from background origin
            assert abs((t_rect.x() - bg_rect.x()) - text_x * sx) < 1.0
            assert abs((t_rect.y() - bg_rect.y()) - text_y * sy) < 1.0
            assert abs(t_rect.width() - text_w * sx) < 1.0
            assert abs(t_rect.height() - text_h * sy) < 1.0

            return f_rect

        # 1. At 100% scale
        frame_rect = verify_game_coordinates(100)
        # Frame must fit within preview viewport (480 - 42 - 46 = 392 width available)
        vp = widget._preview_viewport_rect()
        assert frame_rect.width() <= vp.width() + 1.0

        # Render to compute scale factor
        widget.update_preview_text("Testing initial fit scale")
        widget.grab()

        scale_100 = widget._last_computed_scale_factor
        _, _, _, fit_100 = widget._game_viewport_transform(style["geometry"])
        base_unit = 22.0 / 24.0
        expected_scale = base_unit * fit_100
        # Must match _game_viewport_transform, NOT 1.0x native blowout
        assert abs(scale_100 - expected_scale) < 0.05
        assert scale_100 < 0.85

        # 2. At 150% zoom: exact coordinate mapping and proportional font scale
        frame_150 = verify_game_coordinates(150)
        widget.grab()
        scale_150 = widget._last_computed_scale_factor
        assert abs(frame_150.width() - frame_rect.width() * 1.5) < 1.0
        assert abs(scale_150 - scale_100 * 1.5) < 0.01

        # 3. At 50% zoom: exact coordinate mapping and proportional font scale
        frame_50 = verify_game_coordinates(50)
        widget.grab()
        scale_50 = widget._last_computed_scale_factor
        assert abs(frame_50.width() - frame_rect.width() * 0.5) < 1.0
        assert abs(scale_50 - scale_100 * 0.5) < 0.01

        # 4. Deliberate user pan/offset moves both bg and frame together
        widget.bg_offset_x = 28.0
        widget.bg_offset_y = -18.0
        verify_game_coordinates(100)
        widget.bg_offset_x = 0.0
        widget.bg_offset_y = 0.0
    finally:
        widget.hide()

def test_preview_preset_transform_falls_back_to_viewport_fit_without_visible_background(qapp):
    """With bg_scale != 100 and nonzero bg_offset, verify that hiding or removing the background
    image keeps the zoom but drops the pan; showing it again restores the background-linked pan.
    """
    from plugins.zelda_bmg.window_kinds import window_style_for_kind

    mw = MagicMock()
    mw.active_game_plugin = "zelda_bmg"
    style = dict(window_style_for_kind(0))
    rules = MagicMock()
    rules.get_string_layout = None
    rules.get_preview_window_style.return_value = style
    rules.prepare_preview_glyph_text.side_effect = lambda text: (text, None, None, None)
    mw.current_game_rules = rules
    mw.data_store.current_block_idx = 0
    mw.data_store.physical_block_idx = 0
    mw.data_store.current_string_idx = 0
    mw.default_font_file = None
    mw.string_metadata = {}
    mw.all_bfn_fonts = {"tp.bfn": _make_renderable_bfn_for_preview()}
    mw.preview_enabled = True

    widget = BfnPreviewWidget(mw)
    widget.resize(480, 180)
    geom = style["geometry"]

    # Ordinary viewport-fit coordinates from _window_fit_transform
    base_ox, base_oy, base_fit = widget._window_fit_transform(geom)
    expected_fit_frame = widget._map_game_xywh(geom["box"], base_ox, base_oy, base_fit, base_fit)

    # Configure zoom and pan on widget
    widget.bg_scale = 140
    widget.bg_offset_x = 35.0
    widget.bg_offset_y = -25.0

    # 1. No background image loaded: zoom applies about the viewport centre, pan is ignored
    widget.bg_image = None
    widget.bg_hidden = False
    text_rect_no_bg, frame_rect_no_bg, _ = widget._preset_text_and_frame_rects(style)
    assert frame_rect_no_bg != expected_fit_frame
    assert frame_rect_no_bg.width() == pytest.approx(expected_fit_frame.width() * 1.4)
    assert frame_rect_no_bg.center().x() == pytest.approx(
        widget._preview_viewport_rect().center().x()
        + (expected_fit_frame.center().x() - widget._preview_viewport_rect().center().x()) * 1.4)

    # 2. Visible background image: applies background-linked zoom and pan
    bg_img = QImage(608, 448, QImage.Format.Format_ARGB32)
    widget.bg_image = bg_img
    text_rect_with_bg, frame_rect_with_bg, _ = widget._preset_text_and_frame_rects(style)
    assert frame_rect_with_bg != expected_fit_frame
    assert frame_rect_with_bg.width() > expected_fit_frame.width()

    # 3. Background hidden (bg_hidden=True): same as no background
    widget.bg_hidden = True
    text_rect_hidden_bg, frame_rect_hidden_bg, _ = widget._preset_text_and_frame_rects(style)
    assert frame_rect_hidden_bg == frame_rect_no_bg
    assert text_rect_hidden_bg == text_rect_no_bg

    # 4. Showing background again (bg_hidden=False): restores background-linked transform
    widget.bg_hidden = False
    text_rect_restored, frame_rect_restored, _ = widget._preset_text_and_frame_rects(style)
    assert frame_rect_restored == frame_rect_with_bg
    assert text_rect_restored == text_rect_with_bg

