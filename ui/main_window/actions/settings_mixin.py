"""Main window actions: settings, save, revert, undo, tag mappings, widths."""
from __future__ import annotations
from pathlib import Path
import copy
import json
import time
from PyQt6.QtWidgets import QMessageBox
from utils.logging_utils import log_info, log_error
from core.plugin_call import safe_call
from ui.settings_dialog import SettingsDialog
from core.i18n import tr
from core.project_library import publish
from dialogs.publish_dialog import PublishDialog


def _detection_settings_changed(previous, current, problem_ids):
    """Compare effective detection values, where missing problem IDs default to enabled."""
    relevant_ids = set(problem_ids) or (set(previous) | set(current))
    return any(
        previous.get(problem_id, True) != current.get(problem_id, True)
        for problem_id in relevant_ids
    )


def _minutes(seconds: float) -> str:
    """``m:ss`` for a build's progress line."""
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


class MainWindowSettingsActionsMixin:
    """Settings / save / revert / undo / tag-mapping / width actions."""

    def open_settings_dialog(self, add_tool=False):
        """Open settings dialog; ``add_tool`` opens it on a new row in Project → Tools."""
        log_info("Opening settings dialog...")
        
        # Save current rules values to compare later
        old_game_dialog_max_width = self.mw.game_dialog_max_width_pixels
        old_line_width_warning = self.mw.line_width_warning_threshold_pixels
        old_lines_per_page = getattr(self.mw, 'lines_per_page', 4)
        old_detection_enabled = copy.deepcopy(getattr(self.mw, 'detection_enabled', {}))
        old_tag_mappings = copy.deepcopy(getattr(self.mw, 'default_tag_mappings', {}))
        old_use_per_window_layouts = getattr(self.mw, 'use_per_window_layouts', True)
        old_fonts_dir_path = getattr(self.mw, 'fonts_dir_path', '')
        old_default_font_file = getattr(self.mw, 'default_font_file', '') or ''
        old_window_layouts = None
        rules = getattr(self.mw, 'current_game_rules', None)
        if safe_call(rules, 'get_window_layout_groups', default=None):
            old_window_layouts = copy.deepcopy(safe_call(rules, 'get_window_layouts_document'))
        
        dialog = SettingsDialog(self.mw)
        if add_tool:
            dialog.start_new_tool()
        
        if not dialog.exec():
            log_info("Settings dialog cancelled.")
            return

        new_settings = dialog.get_settings()
        
        # Compare effective scan inputs so transient UI interactions do not trigger scans.
        new_game_dialog_max_width = new_settings.get('game_dialog_max_width_pixels', old_game_dialog_max_width)
        new_line_width_warning = new_settings.get('line_width_warning_threshold_pixels', old_line_width_warning)
        new_lines_per_page = new_settings.get('lines_per_page', old_lines_per_page)
        new_window_layouts = getattr(dialog, '_zelda_window_layouts_document', None)
        dialog.rules_changed_requires_rescan = any((
            new_game_dialog_max_width != old_game_dialog_max_width,
            new_line_width_warning != old_line_width_warning,
            new_lines_per_page != old_lines_per_page,
            _detection_settings_changed(
                old_detection_enabled,
                new_settings.get('detection_enabled', {}),
                safe_call(rules, 'get_problem_definitions', default={}) or {},
            ),
            new_settings.get('default_tag_mappings', {}) != old_tag_mappings,
            getattr(dialog, 'font_map_changed_requires_rescan', False),
            new_settings.get('fonts_dir_path', old_fonts_dir_path) != old_fonts_dir_path,
            (new_settings.get('default_font_file') or '') != old_default_font_file,
            new_settings.get('use_per_window_layouts', old_use_per_window_layouts) != old_use_per_window_layouts,
            new_window_layouts is not None and new_window_layouts != old_window_layouts,
        ))
        
        new_font_file = new_settings.get('default_font_file') or ""
        old_font_file = getattr(self.mw, 'default_font_file', '') or ""
        font_file_changed = new_font_file != old_font_file
        
        spellchecker_lang_changed = new_settings.get('spellchecker_language') != self.mw.spellchecker_manager.language
        spellchecker_enabled_changed = new_settings.get('spellchecker_enabled') != self.mw.spellchecker_manager.enabled

        restore_session_before = self.mw.restore_unsaved_on_startup

        # Apply ALL new settings to self.mw immediately so they are captured by subsequent save_settings()
        for key, value in new_settings.items():
            setattr(self.mw, key, value)
            if hasattr(self.mw, 'settings_manager') and hasattr(self.mw.settings_manager, 'set'):
                self.mw.settings_manager.set(key, value)
        toolbar_builder = getattr(self.mw, 'toolbar_builder', None)
        if toolbar_builder is not None:
            toolbar_builder.refresh_external_tool_actions()
        if hasattr(self.mw, 'toggle_preview_action'):
            self.mw.toggle_preview_action.setChecked(bool(self.mw.preview_enabled))
        if hasattr(self.mw, 'ui_updater'):
            self.mw.ui_updater.update_preview_visibility(
                bool(self.mw.preview_enabled), persist=False
            )

        if not (dialog.plugin_changed_requires_restart or dialog.theme_changed_requires_restart or font_file_changed):
            self.mw.string_settings_updater.update_string_settings_panel()

        if dialog.plugin_changed_requires_restart or dialog.theme_changed_requires_restart or font_file_changed:
            log_info(f"Restart required. Plugin change: {dialog.plugin_changed_requires_restart}, Theme change: {dialog.theme_changed_requires_restart}, Font file change: {font_file_changed}")
            
            self.mw.current_font_size = new_settings.get('font_size')
            self.mw.show_multiple_spaces_as_dots = new_settings.get('show_multiple_spaces_as_dots')
            self.mw.space_dot_color_hex = new_settings.get('space_dot_color_hex')
            self.mw.restore_unsaved_on_startup = new_settings.get('restore_unsaved_on_startup')
            self.mw.default_font_file = new_settings.get('default_font_file')

            self.mw.settings_manager.save_settings()

            self.mw.active_game_plugin = new_settings.get('active_game_plugin')
            self.mw.theme = new_settings.get('theme')
            log_info(f"Set new active plugin: {self.mw.active_game_plugin}, theme: {self.mw.theme}, font file: {self.mw.default_font_file}")

            # Update plugin and paths in current project if project is open
            if hasattr(self.mw, 'project_manager') and self.mw.project_manager and \
               hasattr(self.mw.project_manager, 'current_project') and self.mw.project_manager.current_project:
                proj = self.mw.project_manager.current_project
                proj.plugin_name = self.mw.active_game_plugin
                proj.metadata['source_path'] = new_settings.get('original_file_path')
                proj.metadata['translation_path'] = new_settings.get('edited_file_path')
                proj.metadata['is_directory_mode'] = new_settings.get('is_directory_mode', False)
                proj.metadata['auto_generate_translation_path'] = new_settings.get('auto_generate_translation_path', False)
                
                # Save project-specific settings to metadata
                self.mw.project_manager.save_settings_to_project(self.mw)
                self.mw.project_manager.save()
                log_info(f"Updated project plugin to '{self.mw.active_game_plugin}', paths, and saved project with settings")

            self.mw.settings_manager.save_settings()
            
            self.mw.is_restart_in_progress = True
            self.helper.restart_application()
        else:
            log_info("Settings changed without restart. Applying settings.")
            
            initial_paths = (self.mw.data_store.json_path, self.mw.data_store.edited_json_path)
            restore_session_after = self.mw.restore_unsaved_on_startup
            
            if restore_session_before and not restore_session_after and self.mw.data_store.unsaved_changes:
                reply = QMessageBox.question(self.mw, tr('Discard Unsaved Changes?'),
                                             tr('You have disabled session restore.\nDo you want to discard the current unsaved changes now?'),
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.Yes:
                    self.mw.data_store.edited_data.clear()
                    self.mw.data_store.unsaved_changes = False
                    self.mw.helper.rebuild_unsaved_block_indices()
                    if hasattr(self.mw, 'ui_updater'):
                        self.mw.ui_updater.update_title()
                        self.mw.ui_updater.populate_blocks()
                        self.mw.ui_updater.populate_current_view()
                    if hasattr(self.mw, 'preview_text_edit'):
                        self.mw.preview_text_edit.viewport().update()
                    if hasattr(self.mw, 'edited_text_edit'):
                        self.mw.edited_text_edit.viewport().update()

                    log_info("User discarded unsaved changes after disabling session restore.")

            if spellchecker_enabled_changed:
                self.mw.spellchecker_manager.set_enabled(new_settings.get('spellchecker_enabled', False))
            
            if spellchecker_lang_changed:
                self.mw.spellchecker_manager.reload_dictionary(new_settings.get('spellchecker_language', 'uk'))
            
            if spellchecker_enabled_changed or spellchecker_lang_changed:
                if hasattr(self.mw, 'edited_text_edit'):
                    self.mw.edited_text_edit.highlighter.rehighlight()

            self.mw.settings_manager.save_settings()

            # Handle path changes
            is_project_active = hasattr(self.mw, 'project_manager') and self.mw.project_manager and \
                               self.mw.project_manager.current_project is not None
            
            new_orig = new_settings.get('original_file_path')
            new_edited = new_settings.get('edited_file_path')
            new_is_dir = new_settings.get('is_directory_mode', False)
            new_auto_gen = new_settings.get('auto_generate_translation_path', False)

            if is_project_active:
                proj = self.mw.project_manager.current_project
                old_source = proj.metadata.get('source_path', '')
                old_translation = proj.metadata.get('translation_path', '')
                old_is_dir = proj.metadata.get('is_directory_mode', False)
                old_auto_gen = proj.metadata.get('auto_generate_translation_path', False)
                
                paths_changed = (new_orig != old_source or 
                                 new_edited != old_translation or 
                                 new_is_dir != old_is_dir or
                                 new_auto_gen != old_auto_gen)
                
                if paths_changed:
                    log_info(f"Project paths/mode updated: source='{new_orig}', translation='{new_edited}', is_dir={new_is_dir}, auto_gen={new_auto_gen}")
                    proj.metadata['source_path'] = new_orig
                    proj.metadata['translation_path'] = new_edited
                    proj.metadata['is_directory_mode'] = new_is_dir
                    proj.metadata['auto_generate_translation_path'] = new_auto_gen
                
                self.mw.project_manager.save_settings_to_project(self.mw)
                self.mw.project_manager.save()
                log_info("Saved project-specific settings to project metadata")
                
                if paths_changed:
                    # Re-sync files because paths changed!
                    self.mw.project_manager.sync_project_files(plugin=self.mw.current_game_rules)
                    # Re-populate blocks
                    if hasattr(self.mw, 'project_action_handler'):
                        self.mw.project_action_handler._populate_blocks_from_project()

                new_ref = new_settings.get('reference_patch_path', '') or ''
                old_ref = getattr(self.mw, 'reference_patch_path', '') or ''
                if new_ref != old_ref:
                    self.mw.reference_patch_path = new_ref
                    if hasattr(self.mw, 'event_handler') and hasattr(self.mw.event_handler, '_apply_reference_path'):
                        self.mw.event_handler._apply_reference_path(new_ref)
            else:
                self.mw.is_directory_mode = new_is_dir
                self.mw.auto_generate_translation_path = new_auto_gen
                if new_orig != initial_paths[0] or new_edited != initial_paths[1]:
                    if new_orig and Path(new_orig).exists():
                        log_info(f"File paths changed in settings. Loading new data from: {new_orig}")
                        self.mw.helper.load_all_data_for_path(new_orig, new_edited, is_initial_load_from_settings=False)

            self.mw.ui_handler.apply_font_size()
            self.mw.helper.reconfigure_all_highlighters()
            self.mw.helper.apply_text_wrap_settings()
            self.mw.ui_handler.update_editor_rules_properties()
            
            if dialog.rules_changed_requires_rescan:
                log_info("Rules were changed. Triggering a full rescan of all issues.")
                QMessageBox.information(self.mw, tr('Settings Changed'), tr('Rules have been updated. Rescanning all issues...'))
                if hasattr(self.mw, 'app_action_handler'):
                    self.mw.app_action_handler.rescan_all_tags()

            # Reload font maps and update combobox in case custom font dir changed
            self.mw.settings_manager.load_all_font_maps()
            self.mw.string_settings_updater.update_font_combobox()
            self.mw.string_settings_updater.update_string_settings_panel()

            if hasattr(self.mw, 'text_operation_handler'):
                self.mw.text_operation_handler._update_preview_content()
                self.mw.text_operation_handler.text_edited()

            if hasattr(self.mw, 'plugin_handler') and self.mw.plugin_handler:
                self.mw.plugin_handler.update_warnings_filter_button()


    def trigger_save_action(self):
        """Trigger save action."""
        log_info("Save action triggered.", category="file_ops")
        try:
            log_info(f"trigger_save_action details: has_app_action_handler={hasattr(self.mw, 'app_action_handler')}, "
                     f"unsaved_changes={getattr(self.mw.data_store, 'unsaved_changes', 'N/A')}, "
                     f"edited_keys_count={len(getattr(self.mw.data_store, 'edited_data', {}))}", category="file_ops")
            
            def on_save_finished(success: bool):
                if success:
                    self.helper.rebuild_unsaved_block_indices()
                    log_info("Save action processed and unsaved block indices rebuilt.", category="file_ops")
                else:
                    log_info("Save action was cancelled or returned False.", category="file_ops")

            self.mw.app_action_handler.save_data_action(ask_confirmation=False, on_finished_callback=on_save_finished)
        except Exception as save_err:
            log_error(f"CRITICAL ERROR in trigger_save_action: {save_err}", exc_info=True, category="file_ops")

    def trigger_revert_action(self):
        """Trigger revert action."""
        log_info("Revert changes file action triggered.")
        if self.mw.data_processor.revert_edited_file_to_original():
            log_info("Revert successful.")
            self.helper.rebuild_unsaved_block_indices()
            if hasattr(self.mw.ui_updater, 'clear_all_problem_block_highlights_and_text'):
                self.mw.ui_updater.clear_all_problem_block_highlights_and_text()
        else: log_info("Revert was cancelled or failed.")

    def trigger_undo_paste_action(self):
        """Trigger undo paste action."""
        log_info("Undo Paste Block action triggered.")
        if not self.mw.can_undo_paste:
            QMessageBox.information(self.mw, tr('Undo Paste'), tr('Nothing to undo for the last paste operation.'))
            if hasattr(self.mw, 'statusBar'): self.mw.statusBar.showMessage("Nothing to undo for paste.", 2000)
            return

        block_to_refresh_ui_for = self.mw.before_paste_block_idx_affected

        keys_to_remove_from_edited_data = [k for k in self.mw.data_store.edited_data.keys() if k[0] == block_to_refresh_ui_for]
        for key_to_remove in keys_to_remove_from_edited_data:
            del self.mw.data_store.edited_data[key_to_remove]
        for key_snapshot, value_snapshot in self.mw.before_paste_edited_data_snapshot.items():
            self.mw.data_store.edited_data[key_snapshot] = value_snapshot
        
        keys_to_remove_from_problems = [k for k in self.mw.data_store.problems_per_subline.keys() if k[0] == block_to_refresh_ui_for]
        for key_to_remove in keys_to_remove_from_problems:
            del self.mw.data_store.problems_per_subline[key_to_remove]
        for key_snapshot, value_snapshot in self.mw.before_paste_problems_per_subline_snapshot.items():
            self.mw.data_store.problems_per_subline[key_snapshot] = value_snapshot.copy() 

        self.helper.rebuild_unsaved_block_indices() 
        self.mw.data_store.unsaved_changes = bool(self.mw.data_store.edited_data) 
        
        if hasattr(self.mw, 'title_status_bar_updater'):
            self.mw.title_status_bar_updater.update_title()
        elif hasattr(self.mw.ui_updater, 'update_title'):
             self.mw.ui_updater.update_title()

        self.mw.is_programmatically_changing_text = True 

        preview_edit = getattr(self.mw, 'preview_text_edit', None)
        if preview_edit and hasattr(preview_edit, 'highlightManager'):
            preview_edit.highlightManager.clearAllProblemHighlights() 

        if hasattr(self.mw, 'block_list_updater'):
            self.mw.block_list_updater.update_block_item_text_with_problem_count(block_to_refresh_ui_for)
        elif hasattr(self.mw.ui_updater, 'update_block_item_text_with_problem_count'):
            self.mw.ui_updater.update_block_item_text_with_problem_count(block_to_refresh_ui_for)

        if hasattr(self.mw, 'preview_updater') and hasattr(self.mw.preview_updater, 'update_preview_for_block'):
            self.mw.preview_updater.populate_current_view()
        elif hasattr(self.mw.ui_updater, 'populate_strings_for_block'):
            self.mw.ui_updater.populate_current_view()
        
        if hasattr(self.mw, 'editor_state_updater') and hasattr(self.mw.editor_state_updater, 'update_editor_content'):
             self.mw.editor_state_updater.update_editor_content()
        elif hasattr(self.mw.ui_updater, 'update_text_views'):
            self.mw.ui_updater.update_text_views()
        
        if self.mw.data_store.current_block_idx != block_to_refresh_ui_for:
            if hasattr(self.mw, 'block_list_updater'):
                self.mw.block_list_updater.update_block_item_text_with_problem_count(block_to_refresh_ui_for)
            elif hasattr(self.mw.ui_updater, 'update_block_item_text_with_problem_count'):
                self.mw.ui_updater.update_block_item_text_with_problem_count(block_to_refresh_ui_for)

        self.mw.is_programmatically_changing_text = False 
        self.mw.can_undo_paste = False
        if hasattr(self.mw, 'undo_paste_action'): self.mw.undo_paste_action.setEnabled(False)
        if hasattr(self.mw, 'statusBar'): self.mw.statusBar.showMessage("Last paste operation undone.", 2000)

    def trigger_reload_tag_mappings(self):
        """Trigger reload tag mappings."""
        log_info("Reload Tag Mappings action triggered.")
        
        if not self.mw.settings_manager: return
        plugin_config_path = self.mw.settings_manager._get_plugin_config_path()
        if not plugin_config_path or not Path(plugin_config_path).exists():
            QMessageBox.warning(self.mw, tr('Reload Error'), tr('Plugin configuration file not found.'))
            return

        try:
            with open(plugin_config_path, 'r', encoding='utf-8') as f:
                plugin_data = json.load(f)
            
            if "default_tag_mappings" in plugin_data:
                self.mw.default_tag_mappings = plugin_data["default_tag_mappings"]
                QMessageBox.information(self.mw, tr('Tag Mappings Reloaded'), f"Default tag mappings reloaded from\n{Path(plugin_config_path).name}.")
                if self.mw.data_store.current_block_idx != -1:
                    if QMessageBox.question(self.mw, tr('Rescan Block'), tr('Rescan the current block with the new mappings?'), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes) == QMessageBox.StandardButton.Yes:
                        self.mw.issue_scan_handler.rescan_issues_for_single_block(self.mw.data_store.current_block_idx, use_default_mappings=True)
            else:
                QMessageBox.warning(self.mw, tr('Reload Error'), tr("'default_tag_mappings' not found in plugin config."))

        except Exception as e:
            QMessageBox.critical(self.mw, tr('Reload Error'), f"Failed to read plugin config:\n{e}")

    def handle_add_tag_mapping_request(self, bracket_tag: str, curly_tag: str):
        """Handle add tag mapping request."""
        log_info(f"Received request to map '{bracket_tag}' -> '{curly_tag}'")
        if not bracket_tag or not curly_tag:
            QMessageBox.warning(self.mw, tr('Add Tag Mapping Error'), tr('Both tags must be non-empty.'))
            return
        if not hasattr(self.mw, 'default_tag_mappings'): self.mw.default_tag_mappings = {}
        if bracket_tag in self.mw.default_tag_mappings and self.mw.default_tag_mappings[bracket_tag] == curly_tag:
            QMessageBox.information(self.mw, tr('Add Tag Mapping'), f"Mapping '{bracket_tag}' -> '{curly_tag}' already exists.")
            return
        reply = QMessageBox.StandardButton.Yes
        if bracket_tag in self.mw.default_tag_mappings:
            reply = QMessageBox.question(self.mw, tr('Confirm Overwrite'),
                                         f"Tag '{bracket_tag}' is already mapped to '{self.mw.default_tag_mappings[bracket_tag]}'.\n"
                                         f"Overwrite with '{curly_tag}'?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.mw.default_tag_mappings[bracket_tag] = curly_tag
            log_info(f"Added/Updated mapping: {bracket_tag} -> {curly_tag}. Total mappings: {len(self.mw.default_tag_mappings)}")
            
            # Save mappings immediately to both project settings and project metadata
            if hasattr(self.mw, 'settings_manager'):
                self.mw.settings_manager.save_settings()
            if hasattr(self.mw, 'project_manager') and self.mw.project_manager and self.mw.project_manager.project:
                self.mw.project_manager.save_settings_to_project(self.mw)
                self.mw.project_manager.save()

            QMessageBox.information(self.mw, tr('Tag Mapping Added'),
                                    f"Mapping '{bracket_tag}' -> '{curly_tag}' has been added/updated.\n"
                                    "This change has been saved to the project settings.")
            if self.mw.data_store.current_block_idx != -1:
                if QMessageBox.question(self.mw, tr('Rescan Block'), tr('Rescan the current block with the new mapping now?'), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes) == QMessageBox.StandardButton.Yes:
                    self.mw.issue_scan_handler.rescan_issues_for_single_block(self.mw.data_store.current_block_idx, use_default_mappings=True)
        else: log_info("User cancelled overwrite or no action taken.")

    def show_shortcuts_help(self):
        """Show shortcuts help."""
        from components.help_dialog import show_shortcuts_dialog
        show_shortcuts_dialog(self.mw)


    def trigger_recalculate_widths(self):
        """Force widths, warnings, tree, editors and preview for the whole project."""
        from PyQt6.QtWidgets import QMessageBox
        from utils.utils import clear_width_caches

        clear_width_caches()

        sm = getattr(self.mw, 'settings_manager', None)
        if sm and hasattr(sm, 'load_all_font_maps'):
            sm.load_all_font_maps()
        elif hasattr(self.mw, 'font_map_loader'):
            self.mw.font_map_loader.load_all_font_maps()

        if hasattr(self.mw, 'string_settings_updater'):
            self.mw.string_settings_updater.update_font_combobox()

        ds = getattr(self.mw, 'data_store', None)
        if ds is not None and hasattr(ds, 'clear_indexes'):
            ds.clear_indexes()
        helper = getattr(self.mw, 'helper', None)
        if helper is not None and hasattr(helper, 'rebuild_unsaved_block_indices'):
            helper.rebuild_unsaved_block_indices()

        ui = getattr(self.mw, 'ui_updater', None)
        pu = getattr(ui, 'preview_updater', None) if ui is not None else None
        cache = getattr(pu, 'preview_cache', None) if pu is not None else None
        if cache is not None and hasattr(cache, 'cache'):
            cache.cache.clear()

        preview = getattr(self.mw, 'bfn_preview_widget', None)
        if preview is not None:
            preview._glyph_layout_cache = None

        for name in ('edited_text_edit', 'original_text_edit', 'preview_text_edit'):
            widget = getattr(self.mw, name, None)
            highlighter = getattr(widget, 'highlighter', None) if widget is not None else None
            if highlighter is not None and hasattr(highlighter, 'set_typing_mode'):
                highlighter.set_typing_mode(False, trigger_rehighlight=True)

        def on_recalculate_completed():
            ui = getattr(self.mw, 'ui_updater', None)
            if ui:
                if hasattr(ui, 'populate_blocks'):
                    ui.populate_blocks()
                if hasattr(ui, 'update_text_views'):
                    try:
                        ui.update_text_views(heavy=True)
                    except TypeError:
                        ui.update_text_views()
                if hasattr(ui, 'populate_current_view'):
                    ui.populate_current_view(force=True)

            QMessageBox.information(
                self.mw,
                tr('Rescan complete'),
                tr('Widths, warnings, the block tree, editors and preview have been rebuilt.'),
            )

        if hasattr(self.mw, 'issue_scan_handler'):
            self.mw.issue_scan_handler._perform_initial_silent_scan_all_issues(
                on_completed=on_recalculate_completed, force=True
            )
        else:
            on_recalculate_completed()


    def build_rom(self):
        """Build every build target of the plugin (ROM, ISO, mod folder...), one after another, on workers.

        One progress window and one result for the whole run. A target that fails is reported and the next one
        still builds; Cancel stops the run (targets already built stay)."""
        project_file = getattr(self.mw.project_manager, 'project_file_path', None)
        rules = self.mw.current_game_rules
        targets = (rules.get_build_targets() or []) if rules else []
        title = tr('Build ROM')
        if not project_file or not targets:
            QMessageBox.information(self.mw, title, tr('This project has no build target. Open a project whose game plugin can build.'))
            return
        if getattr(self, '_build_job', None) is not None:
            self.mw.statusBar.showMessage(tr('A build is already running.'), 3000)
            return

        def begin(publish_description=None):
            self._build_run = {'project': project_file, 'targets': list(targets), 'index': 0, 'built': [],
                               'lines': [], 'failed': False, 'publish': publish_description}
            self._build_dialog = self._build_progress_dialog(title, self._cancel_build)
            self.mw.statusBar.showMessage(tr('Building...'))
            self._start_build_target()

        def start(success=True):
            if success is False:
                return
            publishing = [t['label'] for t in targets if publish.spec_of(t)]
            if not publishing:
                begin()
                return
            # A target that publishes: ask first (publish or not, what is new), without blocking the window.
            dialog = PublishDialog(self.mw, publishing)
            dialog.accepted.connect(lambda: begin(dialog.publish_description()))
            dialog.finished.connect(dialog.deleteLater)
            self._publish_dialog = dialog
            dialog.open()

        if getattr(self.mw.data_store, 'unsaved_changes', False):
            self.mw.app_action_handler.save_data_action(ask_confirmation=False, on_finished_callback=start)
        else:
            start()

    def _start_build_target(self):
        """Start the worker of the run's current target."""
        from core.project_library.plugin_facts import default_load_rules
        from ui.project_manager.tasks import ActionJob
        run = self._build_run
        target = run['targets'][run['index']]
        job = ActionJob(run['project'], target['id'], default_load_rules, publish_description=run.get('publish'))
        self._build_job = job
        job.progress.connect(self._build_progress)
        job.published.connect(lambda text: self._build_run['lines'].append(text))
        job.done.connect(self._build_done)
        job.failed.connect(self._build_failed)
        job.cancelled.connect(lambda: self._build_ended(tr('Build cancelled'), self._build_summary(), False))
        job.start()

    def _cancel_build(self):
        job = getattr(self, '_build_job', None)
        if job is not None:
            job.requestInterruption()

    def _build_summary(self):
        """What the run built and what failed so far, in target order."""
        return '\n'.join((getattr(self, '_build_run', None) or {}).get('lines', []))

    def _build_failed(self, message):
        run = self._build_run
        run['failed'] = True
        run['lines'].append(tr('{0} failed: {1}', run['targets'][run['index']]['label'], message))
        self._next_build_target()

    def _next_build_target(self):
        """Start the next target, or end the run with one result for every target."""
        run = self._build_run
        run['index'] += 1
        if run['index'] < len(run['targets']):
            self._start_build_target()
            return
        if run['built']:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices
            from core.project_library.build import BUILD_DIR_NAME
            if len(run['targets']) > 1:
                # Each target builds into build/<target id>: their shared folder opens once.
                folder = Path(run['project']).parent / BUILD_DIR_NAME
            else:
                first = Path(run['built'][0])
                folder = first if first.is_dir() else first.parent
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        if run['failed']:
            self._build_ended(tr('Build failed'), self._build_summary(), True)
        else:
            self._build_ended(self._build_summary(), '', False)

    def _build_progress_dialog(self, title, on_cancel):
        """A fixed-size progress window for the build; Cancel calls ``on_cancel``."""
        from PyQt6.QtWidgets import QProgressDialog
        dialog = QProgressDialog(tr('Building...'), tr('Cancel'), 0, 100, self.mw)
        dialog.setWindowTitle(title)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        dialog.canceled.connect(on_cancel)
        self._build_started = time.monotonic()
        hint = dialog.sizeHint()
        dialog.setFixedSize(max(460, hint.width()), hint.height())
        dialog.show()
        return dialog

    def _build_progress(self, percent, text):
        percent = max(0, min(100, int(percent)))
        run = getattr(self, '_build_run', None)
        if run and len(run['targets']) > 1:
            # One bar for the run: each target takes its share; the step text names the target.
            count, index = len(run['targets']), run['index']
            text = f"{run['targets'][index]['label']} ({index + 1}/{count}): {text or tr('Building...')}"
            percent = (index * 100 + percent) // count
        now = time.monotonic()
        passed = now - getattr(self, '_build_started', now)
        if 0 < percent < 100:
            timing = tr('{0} passed, about {1} left', _minutes(passed), _minutes(passed * (100 - percent) / percent))
        else:
            timing = tr('{0} passed', _minutes(passed))
        label = f"{text or tr('Building...')} · {timing}"
        self.mw.statusBar.showMessage(f"{label} ({percent} %)")
        dialog = getattr(self, '_build_dialog', None)
        if dialog is not None:
            dialog.setLabelText(label)
            dialog.setValue(percent)

    def _build_done(self, path):
        from core.project_library import build
        warnings = build.read_warnings(path)
        text = tr('Built: {0}', path)
        if warnings:
            text += '\n' + tr('{0} warnings: {1}', len(warnings), warnings[0])
        self._build_run['built'].append(path)
        self._build_run['lines'].append(text)
        self._next_build_target()

    def _build_ended(self, text, detail, error):
        self._build_job = None
        self._build_run = None
        dialog = getattr(self, '_build_dialog', None)
        self._build_dialog = None
        if dialog is not None:
            dialog.canceled.disconnect()
            dialog.close()
            dialog.deleteLater()
        self.mw.statusBar.showMessage(text.split('\n')[0], 5000)
        box = QMessageBox.critical if error else QMessageBox.information
        box(self.mw, tr('Build ROM'), text + ('\n\n' + detail if detail else ''))

    def run_external_script(self, tool_index=0):
        """Asynchronously run configured external script (e.g. ROM builder / emulator)"""
        from ui.settings.script_launch_worker import ScriptLaunchController
        from PyQt6.QtWidgets import QMessageBox

        tools = getattr(self.mw, 'external_tools', [])
        tool = tools[tool_index] if isinstance(tools, list) and 0 <= tool_index < len(tools) else {}
        script_path = str(tool.get('path', '')).strip()
        tool_name = str(tool.get('name', '')).strip() or tr('External Tool')
        if not script_path:
            QMessageBox.warning(
                self.mw,
                tr('Run External Tool/Script'),
                tr('No script or tool path configured.\n\nPlease go to Settings → Project → Tools and set the path.')
            )
            return
        controller = getattr(self.mw, "script_launch_controller", None)
        if controller is None:
            controller = ScriptLaunchController(self.mw)
            self.mw.script_launch_controller = controller
        controller.launch(tool_name, script_path)
