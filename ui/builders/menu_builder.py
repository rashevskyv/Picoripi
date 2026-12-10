"""Build the main menu."""
from PyQt6.QtWidgets import QMenu, QStyle, QToolButton, QToolTip
from PyQt6.QtGui import QAction
from PyQt6.QtGui import QIcon, QKeySequence, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt, QObject, QEvent
from pathlib import Path
from core.i18n import tr

class MenuToolTipEventFilter(QObject):
    """Menu tool tip event filter implementation."""
    def eventFilter(self, watched, event):
        """Eventfilter."""
        if isinstance(watched, QMenu):
            if event.type() == QEvent.Type.ToolTip:
                action = watched.actionAt(event.pos())
                if action and not action.isEnabled():
                    tooltip = action.toolTip()
                    if tooltip:
                        QToolTip.showText(event.globalPos(), tooltip, watched)
                        return True
        return super().eventFilter(watched, event)

class MenuBuilder:
    """Menu builder implementation."""
    def __init__(self, main_window):
        """Initialize a new instance."""
        self.mw = main_window
        self.style = main_window.style()
        self.tooltip_filter = MenuToolTipEventFilter(main_window)

    def build_all(self):
        """Create all."""
        menubar = self.mw.menuBar()
        self._build_file_menu(menubar)
        self._build_edit_menu(menubar)
        self._build_view_menu(menubar)
        self._build_tools_menu(menubar)
        self._build_navigation_menu(menubar)
        self._build_bookmarks_menu(menubar)
        self._build_language_menu(menubar)
        self._build_help_menu(menubar)

    def _build_file_menu(self, menubar):
        """Internal helper to create file menu."""
        file_menu = menubar.addMenu(tr('&File'))
        file_menu.setToolTipsVisible(True)
        file_menu.installEventFilter(self.tooltip_filter)
        
        open_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
        save_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        reload_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
        exit_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_DialogCloseButton)
        settings_icon = QIcon.fromTheme('settings', self.style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))

        # Project actions
        self.mw.new_project_action = QAction(QIcon.fromTheme("document-new"), tr('&New Project...'), self.mw)
        self.mw.new_project_action.setShortcut('Ctrl+N')
        file_menu.addAction(self.mw.new_project_action)

        self.mw.open_project_action = QAction(open_icon, tr('&Open Project...'), self.mw)
        self.mw.open_project_action.setShortcut('Ctrl+O')
        file_menu.addAction(self.mw.open_project_action)

        # Recent Projects submenu
        self.mw.recent_projects_menu = QMenu(tr('Recent Projects'), self.mw)
        self.mw.recent_projects_menu.installEventFilter(self.tooltip_filter)
        file_menu.addMenu(self.mw.recent_projects_menu)

        self.mw.project_manager_action = QAction(tr('Project Manager...'), self.mw)
        self.mw.project_manager_action.setShortcut('Ctrl+Shift+M')
        file_menu.addAction(self.mw.project_manager_action)

        self.mw.close_project_action = QAction(tr('&Close Project'), self.mw)
        self.mw.close_project_action.setEnabled(False)
        file_menu.addAction(self.mw.close_project_action)
        file_menu.addSeparator()

        # Block actions
        self.mw.import_block_action = QAction(QIcon.fromTheme("document-import"), tr('&Import Block...'), self.mw)
        self.mw.import_block_action.setEnabled(False)
        self.mw.import_block_action.setToolTip(tr('This action is only available in Project mode (within a .uiproj project).'))
        file_menu.addAction(self.mw.import_block_action)

        self.mw.import_directory_action = QAction(QIcon.fromTheme("folder-open"), tr('Import &Directory...'), self.mw)
        self.mw.import_directory_action.setEnabled(False)
        self.mw.import_directory_action.setToolTip(tr('This action is only available in Project mode (within a .uiproj project).'))
        file_menu.addAction(self.mw.import_directory_action)
        file_menu.addSeparator()

        self.mw.save_action = QAction(save_icon, tr('&Save Changes'), self.mw)
        self.mw.save_action.setShortcut('Ctrl+S')
        self.mw.save_action.setToolTip(
            tr('<b>Save changes</b><br>Click — write every unsaved string to the translation files (Ctrl+S).<br>Right-click a block in the tree — “Save changes for …” saves just that block or selection.<br>Use “Show Unsaved Only” above the tree to see what is still pending.')
        )
        file_menu.addAction(self.mw.save_action)

        self.mw.save_as_action = QAction(QIcon.fromTheme("document-save-as"), tr('Save Changes &As...'), self.mw)
        file_menu.addAction(self.mw.save_as_action)
        file_menu.addSeparator()

        self.mw.reload_action = QAction(reload_icon, tr('Reload Original'), self.mw)
        file_menu.addAction(self.mw.reload_action)

        self.mw.revert_action = QAction(QIcon.fromTheme("document-revert"), tr('&Revert Changes File to Original...'), self.mw)
        file_menu.addAction(self.mw.revert_action)
        file_menu.addSeparator()

        self.mw.export_translations_action = QAction(QIcon.fromTheme("document-export"), tr('&Export Translations to JSON...'), self.mw)
        self.mw.export_translations_action.setEnabled(False)
        file_menu.addAction(self.mw.export_translations_action)

        self.mw.update_memory_context_action = QAction(tr('Update Translation Memory with Context'), self.mw)
        self.mw.update_memory_context_action.setEnabled(False)
        file_menu.addAction(self.mw.update_memory_context_action)

        self.mw.restore_memory_context_action = QAction(tr('Restore Translation Memory Before the Context Update'), self.mw)
        self.mw.restore_memory_context_action.setEnabled(False)
        file_menu.addAction(self.mw.restore_memory_context_action)

        self.mw.fill_terms_action = QAction(tr('Fill Terms from the Glossary...'), self.mw)
        self.mw.fill_terms_action.setEnabled(False)
        file_menu.addAction(self.mw.fill_terms_action)

        self.mw.export_original_action = QAction(QIcon.fromTheme("document-export"), tr('&Export Original to JSON...'), self.mw)
        self.mw.export_original_action.setEnabled(False)
        file_menu.addAction(self.mw.export_original_action)

        self.mw.import_translations_action = QAction(QIcon.fromTheme("document-import"), tr('&Import Translations from JSON...'), self.mw)
        self.mw.import_translations_action.setEnabled(False)
        file_menu.addAction(self.mw.import_translations_action)
        file_menu.addSeparator()

        self.mw.reload_tag_mappings_action = QAction(QIcon.fromTheme("preferences-system"), tr('Reload &Tag Mappings from Settings'), self.mw)
        file_menu.addAction(self.mw.reload_tag_mappings_action)
        file_menu.addSeparator()

        self.mw.open_settings_action = QAction(settings_icon, tr('&Settings...'), self.mw)
        self.mw.open_settings_action.setShortcut('Ctrl+P')
        self.mw.open_settings_action.setToolTip(
            tr('<b>Settings</b><br>Click — open application settings: AI provider and prompts, spelling, plugins, external script (Ctrl+P).')
        )
        file_menu.addAction(self.mw.open_settings_action)
        file_menu.addSeparator()

        self.mw.exit_action = QAction(exit_icon, tr('E&xit'), self.mw)
        self.mw.exit_action.triggered.connect(self.mw.close)
        file_menu.addAction(self.mw.exit_action)

    def _build_edit_menu(self, menubar):
        """Internal helper to create edit menu."""
        edit_menu = menubar.addMenu(tr('&Edit'))
        edit_menu.setObjectName('&Edit')
        edit_menu.setToolTipsVisible(True)
        edit_menu.installEventFilter(self.tooltip_filter)

        def _icon_path(file_name: str) -> str:
            """Internal helper to icon path."""
            project_root = Path(__file__).resolve().parent.parent.parent
            return str(project_root / 'resources' / 'icons' / file_name)

        undo_local = _icon_path('undo.svg')
        redo_local = _icon_path('redo.svg')

        undo_icon = QIcon(undo_local) if Path(undo_local).exists() else QIcon.fromTheme("edit-undo", self.style.standardIcon(QStyle.StandardPixmap.SP_ArrowBack))
        redo_icon = QIcon(redo_local) if Path(redo_local).exists() else QIcon.fromTheme("edit-redo", self.style.standardIcon(QStyle.StandardPixmap.SP_ArrowForward))
        find_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView)

        self.mw.undo_typing_action = QAction(undo_icon, tr('&Undo Typing'), self.mw)
        self.mw.undo_typing_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.mw.undo_typing_action.setToolTip(
            tr('<b>Undo</b><br>Click — undo the last edit (Ctrl+Z).<br>Works from the editor and from the Speaker field.')
        )
        edit_menu.addAction(self.mw.undo_typing_action)

        self.mw.redo_typing_action = QAction(redo_icon, tr('&Redo Typing'), self.mw)
        self.mw.redo_typing_action.setShortcuts([QKeySequence.StandardKey.Redo, QKeySequence('Ctrl+Shift+Z')])
        self.mw.redo_typing_action.setToolTip(
            tr('<b>Redo</b><br>Click — redo the edit you just undid (Ctrl+Y or Ctrl+Shift+Z).')
        )
        edit_menu.addAction(self.mw.redo_typing_action)
        edit_menu.addSeparator()

        # Create a dynamic beautiful icon for Restore Translation (document sheet with a blue arrow pointing right)
        pixmap_r = QPixmap(32, 32)
        pixmap_r.fill(Qt.GlobalColor.transparent)
        painter_r = QPainter(pixmap_r)
        painter_r.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_r.setPen(QColor("#7f8c8d"))
        painter_r.setBrush(QColor("#ffffff"))
        
        from PyQt6.QtGui import QPolygonF
        from PyQt6.QtCore import QPointF
        paper_poly = QPolygonF([
            QPointF(4, 4),
            QPointF(14, 4),
            QPointF(20, 10),
            QPointF(20, 26),
            QPointF(4, 26)
        ])
        painter_r.drawPolygon(paper_poly)
        painter_r.drawLine(14, 4, 14, 10)
        painter_r.drawLine(14, 10, 20, 10)
        painter_r.setPen(QColor("#bdc3c7"))
        painter_r.drawLine(7, 10, 11, 10)
        painter_r.drawLine(7, 14, 15, 14)
        painter_r.drawLine(7, 18, 17, 18)
        painter_r.drawLine(7, 22, 13, 22)
        painter_r.setPen(QColor("#0078d7"))
        painter_r.setBrush(QColor("#0078d7"))
        arrow_pen = painter_r.pen()
        arrow_pen.setColor(QColor("#0078d7"))
        arrow_pen.setWidth(3)
        painter_r.setPen(arrow_pen)
        painter_r.drawLine(10, 15, 23, 15)
        arrow_head = QPolygonF([
            QPointF(19, 10),
            QPointF(26, 15),
            QPointF(19, 20)
        ])
        painter_r.setPen(Qt.PenStyle.NoPen)
        painter_r.setBrush(QColor("#0078d7"))
        painter_r.drawPolygon(arrow_head)
        painter_r.end()
        menu_restore_icon = QIcon(pixmap_r)

        self.mw.save_translated_action = QAction(QIcon.fromTheme("document-save"), tr('&Save Translated'), self.mw)
        self.mw.save_translated_action.setShortcut('Ctrl+T')
        self.mw.save_translated_action.setEnabled(False)
        edit_menu.addAction(self.mw.save_translated_action)

        self.mw.restore_translated_action = QAction(menu_restore_icon, tr('&Restore Translated'), self.mw)
        self.mw.restore_translated_action.setShortcut('Ctrl+Shift+T')
        self.mw.restore_translated_action.setEnabled(False)
        edit_menu.addAction(self.mw.restore_translated_action)
        edit_menu.addSeparator()

        self.mw.undo_paste_action = QAction(undo_icon, tr('Undo &Paste Block'), self.mw)
        self.mw.undo_paste_action.setEnabled(False)
        edit_menu.addAction(self.mw.undo_paste_action)
        edit_menu.addSeparator()

        self.mw.paste_block_action = QAction(QIcon.fromTheme("edit-paste"), tr('&Paste Block Text'), self.mw)
        self.mw.paste_block_action.setShortcut('Ctrl+Shift+V')
        edit_menu.addAction(self.mw.paste_block_action)
        edit_menu.addSeparator()

        self.mw.find_action = QAction(find_icon, tr('&Find...'), self.mw)
        self.mw.find_action.setShortcut('Ctrl+F')
        self.mw.find_action.setToolTip(
            tr('<b>Find</b><br>Click — show or hide the search panel (Ctrl+F).<br>F3 — find next, Shift+F3 — find previous.<br>Ctrl+H — Advanced Search across the whole project.')
        )
        edit_menu.addAction(self.mw.find_action)

        self.mw.advanced_search_action = QAction(self.style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView), tr('&Advanced Search...'), self.mw)
        self.mw.advanced_search_action.setShortcut('Ctrl+H')
        edit_menu.addAction(self.mw.advanced_search_action)
        edit_menu.addSeparator()
        
        self.mw.auto_fix_action = QAction(QIcon.fromTheme("document-edit"), tr('Auto-&fix Current String'), self.mw)
        self.mw.auto_fix_action.setShortcut(QKeySequence("Ctrl+Shift+A")) 
        self.mw.auto_fix_action.setToolTip(tr('Automatically fix issues in the current string (Ctrl+Shift+A). Ctrl-click to select rules.'))
        edit_menu.addAction(self.mw.auto_fix_action)
        edit_menu.addSeparator()

        self.mw.rescan_all_action = QAction(
            self.style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload), tr('Rescan All'), self.mw
        )
        self.mw.rescan_all_action.setShortcut('Ctrl+Shift+R')
        self.mw.rescan_all_action.setToolTip(
            tr('<b>Rescan All</b><br>Click — force a full rebuild: font widths, every warning, the Blocks tree, editors and the in-game preview (Ctrl+Shift+R).<br>Use this after fonts, tags or width settings change, or if the tree looks stale. Right-click one block for a scan of that block only.')
        )
        edit_menu.addAction(self.mw.rescan_all_action)
        self.mw.recalculate_widths_action = self.mw.rescan_all_action
        self.mw.rescan_all_tags_action = self.mw.rescan_all_action

    def _build_view_menu(self, menubar):
        """Internal helper to create view menu."""
        view_menu = menubar.addMenu(tr('&View'))
        view_menu.setToolTipsVisible(True)
        view_menu.installEventFilter(self.tooltip_filter)
        self.mw.view_menu = view_menu

        preview_icon = self.style.standardIcon(QStyle.StandardPixmap.SP_DesktopIcon)
        self.mw.toggle_preview_action = QAction(preview_icon, tr('&Preview'), self.mw)
        self.mw.toggle_preview_action.setCheckable(True)
        self.mw.toggle_preview_action.setChecked(bool(getattr(self.mw, 'preview_enabled', True)))
        self.mw.toggle_preview_action.setShortcut('Ctrl+Shift+P')
        self.mw.toggle_preview_action.setToolTip(
            tr('<b>Preview</b><br>Click — show or hide the visual in-game text preview under the editor (Ctrl+Shift+P). Checked means visible.')
        )
        view_menu.addAction(self.mw.toggle_preview_action)

        view_menu.addSeparator()
        self.mw.toggle_hide_tags_action = QAction(tr('&Hide Tags'), self.mw)
        self.mw.toggle_hide_tags_action.setShortcut('Ctrl+Q')
        self.mw.toggle_hide_tags_action.setToolTip(tr('Toggle hiding tags in both original and translation texts (Ctrl+Q)'))
        view_menu.addAction(self.mw.toggle_hide_tags_action)


    def _build_tools_menu(self, menubar):
        """Internal helper to create tools menu."""
        tools_menu = menubar.addMenu(tr('&Tools'))
        tools_menu.setObjectName('&Tools')
        tools_menu.setToolTipsVisible(True)
        tools_menu.installEventFilter(self.tooltip_filter)
        self.mw.tools_menu = tools_menu

        # The wizard explains the recommended order, while the direct actions
        # remain available for experienced users.
        self.mw.pipeline_wizard_action = QAction(tr('&Localization Pipeline...'), self.mw)
        self.mw.pipeline_wizard_action.setToolTip(
            tr('<b>Localization Pipeline</b><br>Click — open the guided pipeline: every step in order, how far each one has got, and the tool that does it.')
        )
        tools_menu.addAction(self.mw.pipeline_wizard_action)
        tools_menu.addSeparator()

        # Create a dynamic beautiful icon for Font Editor with letter 'A'
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        
        # Draw a stylish letter 'A' in accent blue
        painter.setPen(QColor("#0078d7"))
        font = QFont("Arial", 22, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "A")
        painter.end()
        bfn_editor_icon = QIcon(pixmap)

        self.mw.bfn_editor_action = QAction(
            bfn_editor_icon,
            tr('&Font Editor...'),
            self.mw
        )
        self.mw.bfn_editor_action.setToolTip(
            tr('<b>Font Editor</b><br>Click — open the game font editor (BFN, N64 ROM, G1T, BFFNT) in a separate window; the project stays open.')
        )
        tools_menu.addAction(self.mw.bfn_editor_action)

        self.mw.texture_window_action = QAction(tr('&Textures...'), self.mw)
        self.mw.texture_window_action.setToolTip(
            tr("<b>Textures</b><br>Click — the game's textures with text (title cards, menu labels): export PNG, redraw, import back into the translation.")
        )
        tools_menu.addAction(self.mw.texture_window_action)

        # Create a dynamic beautiful icon for Script Markup Studio with letter 'R'
        pixmap_r2 = QPixmap(32, 32)
        pixmap_r2.fill(Qt.GlobalColor.transparent)
        painter_r2 = QPainter(pixmap_r2)
        painter_r2.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_r2.setPen(QColor("#8e44ad"))  # Accent purple
        font_r2 = QFont("Arial", 22, QFont.Weight.Bold)
        painter_r2.setFont(font_r2)
        painter_r2.drawText(pixmap_r2.rect(), Qt.AlignmentFlag.AlignCenter, "R")
        painter_r2.end()
        markup_icon = QIcon(pixmap_r2)

        self.mw.script_markup_studio_action = QAction(
            markup_icon,
            tr('Script Markup &Studio...'),
            self.mw
        )
        self.mw.script_markup_studio_action.setToolTip(tr('Convert a raw walkthrough into the standardized script format for MemePalace (Phase 0)'))
        tools_menu.addAction(self.mw.script_markup_studio_action)

        # Create a dynamic beautiful icon for MemePalace Context Builder with letter 'M'
        pixmap_m = QPixmap(32, 32)
        pixmap_m.fill(Qt.GlobalColor.transparent)
        painter_m = QPainter(pixmap_m)
        painter_m.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_m.setPen(QColor("#e81123")) # Stylish accent red/orange
        font_m = QFont("Arial", 22, QFont.Weight.Bold)
        painter_m.setFont(font_m)
        painter_m.drawText(pixmap_m.rect(), Qt.AlignmentFlag.AlignCenter, "M")
        painter_m.end()
        mempalace_icon = QIcon(pixmap_m)

        self.mw.mempalace_builder_action = QAction(
            mempalace_icon,
            tr('Meme&Palace Context Builder...'),
            self.mw
        )
        self.mw.mempalace_builder_action.setToolTip(tr('Weave chronological context walkthrough into your project memory (Ctrl+M)'))
        self.mw.mempalace_builder_action.setShortcut('Ctrl+M')
        tools_menu.addAction(self.mw.mempalace_builder_action)

        # Dynamic icon for the unified glossary pass with letter 'G'
        pixmap_g = QPixmap(32, 32)
        pixmap_g.fill(Qt.GlobalColor.transparent)
        painter_g = QPainter(pixmap_g)
        painter_g.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_g.setPen(QColor("#107c10"))  # Green: builds new data
        font_g = QFont("Arial", 22, QFont.Weight.Bold)
        painter_g.setFont(font_g)
        painter_g.drawText(pixmap_g.rect(), Qt.AlignmentFlag.AlignCenter, "G")
        painter_g.end()

        self.mw.build_glossary_text_action = QAction(
            QIcon(pixmap_g),
            tr('Prepare &Glossary...'),
            self.mw
        )
        self.mw.build_glossary_text_action.setToolTip(
            tr('Seed, discover, describe, and propose glossary translations in one automatic pass')
        )
        tools_menu.addAction(self.mw.build_glossary_text_action)

        self.mw.merge_speakers_action = QAction(tr('&Merge Speakers from Script...'), self.mw)
        self.mw.merge_speakers_action.setToolTip(
            tr('Match the marked-up script against the lines the game data already grouped by speaker, and give those speaker codes their real names')
        )
        tools_menu.addAction(self.mw.merge_speakers_action)

        self.mw.address_forms_action = QAction(tr('Forms of &Address...'), self.mw)
        self.mw.address_forms_action.setToolTip(
            tr('Who speaks to whom formally or informally (ти/ви): character traits, rules between traits and explicit pairs; the prompts carry the answer for every line')
        )
        tools_menu.addAction(self.mw.address_forms_action)

        self.mw.collab_action = QAction(tr('&Work Together...'), self.mw)
        self.mw.collab_action.setToolTip(
            tr('Host a room on this computer or join someone else\'s: edit the same project together and see who is where')
        )
        tools_menu.addAction(self.mw.collab_action)

        self.mw.companion_strings_action = QAction(tr('Sync Translation with &Companion'), self.mw)
        self.mw.companion_strings_action.setToolTip(
            tr('Take the translation edits made on the phone into this project, then send every row to the Companion server')
        )
        tools_menu.addAction(self.mw.companion_strings_action)

        from components.collab_repo.menu import install_menu
        install_menu(self.mw, tools_menu)

        self.mw.progress_action = QAction(tr('&Progress...'), self.mw)
        self.mw.progress_action.setToolTip(
            tr('Open the progress page in the browser: translated and left, by day and by block; in a room, the team board')
        )
        tools_menu.addAction(self.mw.progress_action)

        # AI Batch Translation Submenu
        ai_batch_menu = tools_menu.addMenu(tr('AI &Batch Translation'))
        ai_batch_menu.setToolTipsVisible(True)
        ai_batch_menu.installEventFilter(self.tooltip_filter)

        self.mw.translate_story_action = QAction(
            tr('Translate &Story First (Chronological)...'),
            self.mw
        )
        self.mw.translate_story_action.setToolTip(
            tr('Translate chronological narrative story lines first, establishing canon and characters for downstream blocks.')
        )
        ai_batch_menu.addAction(self.mw.translate_story_action)

        self.mw.translate_remaining_action = QAction(
            tr('Translate &Remaining Blocks (Semantic & System)...'),
            self.mw
        )
        self.mw.translate_remaining_action.setToolTip(
            tr('Translate shops, menus, and system text using narrative context established during story translation.')
        )
        ai_batch_menu.addAction(self.mw.translate_remaining_action)

        self.mw.translate_all_pipeline_action = QAction(
            tr('Translate &All (Story ➔ Semantic Pipeline)...'),
            self.mw
        )
        self.mw.translate_all_pipeline_action.setToolTip(
            tr('Run full multi-agent translation pipeline: Story first, then remaining blocks with canon context.')
        )
        ai_batch_menu.addAction(self.mw.translate_all_pipeline_action)

        # Create a dynamic beautiful icon for Inspect Story Context with letter 'S'
        pixmap_s = QPixmap(32, 32)
        pixmap_s.fill(Qt.GlobalColor.transparent)
        painter_s = QPainter(pixmap_s)
        painter_s.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_s.setPen(QColor("#0078d7")) # Classic Microsoft Blue
        font_s = QFont("Arial", 22, QFont.Weight.Bold)
        painter_s.setFont(font_s)
        painter_s.drawText(pixmap_s.rect(), Qt.AlignmentFlag.AlignCenter, "S")
        painter_s.end()
        story_icon = QIcon(pixmap_s)

        self.mw.inspect_story_context_action = QAction(
            story_icon,
            tr('Inspect &Story Context...'),
            self.mw
        )
        self.mw.inspect_story_context_action.setToolTip(tr('Show timeline, speaker and visual context for the selected row from MemePalace (Ctrl+I)'))
        self.mw.inspect_story_context_action.setShortcut('Ctrl+I')
        tools_menu.addAction(self.mw.inspect_story_context_action)

        # Create a dynamic beautiful icon for MemePalace Database Viewer with letter 'V'
        pixmap_v = QPixmap(32, 32)
        pixmap_v.fill(Qt.GlobalColor.transparent)
        painter_v = QPainter(pixmap_v)
        painter_v.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter_v.setPen(QColor("#107c41")) # Accent Green
        font_v = QFont("Arial", 22, QFont.Weight.Bold)
        painter_v.setFont(font_v)
        painter_v.drawText(pixmap_v.rect(), Qt.AlignmentFlag.AlignCenter, "V")
        painter_v.end()
        viewer_icon = QIcon(pixmap_v)

        self.mw.mempalace_viewer_action = QAction(
            viewer_icon,
            tr('MemePalace Database &Viewer...'),
            self.mw
        )
        self.mw.mempalace_viewer_action.setToolTip(tr('Examine and browse full rooms, visual contexts and character graph relations in local database (Ctrl+Shift+I)'))
        self.mw.mempalace_viewer_action.setShortcut('Ctrl+Shift+I')
        tools_menu.addAction(self.mw.mempalace_viewer_action)
        tools_menu.addSeparator()

        self.mw.fix_all_strings_action = QAction(
            QIcon.fromTheme("edit-find-replace"),
            tr('Fix All Strings...'),
            self.mw
        )
        self.mw.fix_all_strings_action.setToolTip(
            tr('Automatically fix selected types of formatting and layout issues across all strings')
        )
        tools_menu.addAction(self.mw.fix_all_strings_action)

        tools_menu.addSeparator()

        self.mw.export_bmg_json_action = QAction(
            self.style.standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton),
            tr('Export Current BMG to &JSON...'),
            self.mw
        )
        self.mw.export_bmg_json_action.setToolTip(
            tr('Export the text content of the currently selected BMG file to a JSON file for inspection')
        )
        self.mw.export_bmg_json_action.setEnabled(False)
        tools_menu.addAction(self.mw.export_bmg_json_action)

        self.mw.import_bmg_json_action = QAction(
            self.style.standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton),
            tr('Import Current BMG from &JSON...'),
            self.mw
        )
        self.mw.import_bmg_json_action.setToolTip(
            tr('Import BMG text content from an exported JSON file into the currently selected block')
        )
        self.mw.import_bmg_json_action.setEnabled(False)
        tools_menu.addAction(self.mw.import_bmg_json_action)


    def _build_navigation_menu(self, menubar):
        """Internal helper to create navigation menu."""
        self.mw.navigation_menu = menubar.addMenu(tr('&Navigation'))
        self.mw.navigation_menu.setToolTipsVisible(True)
        self.mw.navigation_menu.installEventFilter(self.tooltip_filter)
        
        self.mw.next_block_nav_action = QAction(tr('Next Block Nav'), self.mw)
        self.mw.next_block_nav_action.setShortcut(QKeySequence('Alt+Shift+Down'))
        self.mw.next_block_nav_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.mw.navigation_menu.addAction(self.mw.next_block_nav_action)

        self.mw.prev_block_nav_action = QAction(tr('Previous Block Nav'), self.mw)
        self.mw.prev_block_nav_action.setShortcut(QKeySequence('Alt+Shift+Up'))
        self.mw.prev_block_nav_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.mw.navigation_menu.addAction(self.mw.prev_block_nav_action)

        self.mw.next_folder_nav_action = QAction(tr('Next Folder Nav'), self.mw)
        self.mw.next_folder_nav_action.setShortcut(QKeySequence('Alt+Shift+Right'))
        self.mw.next_folder_nav_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.mw.navigation_menu.addAction(self.mw.next_folder_nav_action)

        self.mw.prev_folder_nav_action = QAction(tr('Previous Folder Nav'), self.mw)
        self.mw.prev_folder_nav_action.setShortcut(QKeySequence('Alt+Shift+Left'))
        self.mw.prev_folder_nav_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.mw.navigation_menu.addAction(self.mw.prev_folder_nav_action)

    def _build_bookmarks_menu(self, menubar):
        """Internal helper to create bookmarks menu."""
        bookmarks_menu = menubar.addMenu(tr('&Bookmarks'))
        bookmarks_menu.setToolTipsVisible(True)
        bookmarks_menu.installEventFilter(self.tooltip_filter)
        self.mw.bookmarks_menu = bookmarks_menu

        # Add Bookmark Action
        self.mw.add_bookmark_action = QAction(tr('&Add Bookmark...'), self.mw)
        self.mw.add_bookmark_action.setShortcut('Ctrl+B')
        self.mw.add_bookmark_action.setToolTip(tr('Add bookmark at the current line of the active block (Ctrl+B)'))
        bookmarks_menu.addAction(self.mw.add_bookmark_action)

        # Clear Bookmarks Action
        self.mw.clear_bookmarks_action = QAction(tr('&Clear All Bookmarks'), self.mw)
        self.mw.clear_bookmarks_action.setToolTip(tr('Delete all bookmarks persistently'))
        bookmarks_menu.addAction(self.mw.clear_bookmarks_action)

        bookmarks_menu.addSeparator()

    def _build_language_menu(self, menubar):
        """Language menu: one entry per locales/*.json that already has translations."""
        from core.i18n import available_languages, current_language, language_names

        language_menu = menubar.addMenu(tr('&Language'))
        language_menu.setToolTipsVisible(True)
        language_menu.installEventFilter(self.tooltip_filter)
        self.mw.language_menu = language_menu
        self.mw.language_actions = {}
        names = language_names()
        current = current_language()
        for code in available_languages():
            label = names.get(code, code)
            action = QAction(label, self.mw)
            action.setCheckable(True)
            action.setChecked(code == current)
            action.setData(code)
            action.setToolTip(tr('Restart is required after changing the interface language.'))
            action.triggered.connect(lambda checked, c=code: self.mw.change_ui_language(c))
            language_menu.addAction(action)
            self.mw.language_actions[code] = action

    def _build_help_menu(self, menubar):
        """Internal helper to create help menu."""
        self.mw.help_shortcuts_action = QAction(QIcon.fromTheme("input-keyboard", self.style.standardIcon(QStyle.StandardPixmap.SP_DialogHelpButton)), tr('&Shortcuts Help'), self.mw)
        self.mw.help_shortcuts_action.setShortcut('F1')
        self.mw.help_shortcuts_action.setToolTip(
            tr("<b>Shortcuts help</b><br>Click — open the full keyboard shortcuts reference (F1).<br>Modifier-clicks are described in each button's own tooltip.")
        )

        help_menu = QMenu(tr('&Help'), menubar)
        help_menu.setToolTipsVisible(True)
        help_menu.installEventFilter(self.tooltip_filter)
        help_menu.addAction(self.mw.help_shortcuts_action)
        
        help_button = QToolButton()
        help_button.setText(tr("Help"))
        help_button.setMenu(help_menu)
        help_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        help_button.setStyleSheet("QToolButton { border: none; padding: 5px 10px; background: transparent; } QToolButton::menu-indicator { image: none; } QToolButton:hover { background-color: rgba(0,0,0,0.1); }")
        menubar.setCornerWidget(help_button, Qt.Corner.TopRightCorner)
