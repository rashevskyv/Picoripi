"""Scan blocks for problems and cache the results."""
# handlers/issue_scan_handler.py
from utils import app_mode
from utils.atomic_io import atomic_write_json
import json
import time
from pathlib import Path
from typing import Any, Optional, Tuple
from PyQt6.QtWidgets import QMessageBox, QProgressDialog
from PyQt6.QtCore import QTimer, Qt
from .base_handler import BaseHandler
from utils.logging_utils import log_info, log_debug, log_error
from utils.constants import APP_VERSION
from core.i18n import tr
from handlers.analyzer_context import analyzer_string_context

ISSUE_RULE_ENGINE_VERSION = 3


class IssueScanHandler(BaseHandler):
    """Handler for issue scan operations."""
    def __init__(self, main_window, data_processor, ui_updater):
        """Initialize a new instance."""
        super().__init__(main_window, data_processor, ui_updater)
        self._progress_dialog = None
        self._scan_total_count = 0
        self._scan_completion_callback = None

    def _get_string_thresholds(self, block_idx: int, string_idx: int) -> Tuple[int, int]:
        """Internal helper to get the string thresholds."""
        string_meta = self.mw.string_metadata.get((block_idx, string_idx), {})
        if "width" in string_meta:
            custom_w = string_meta["width"]
            logical_limit = custom_w
            global_max = getattr(self.mw, 'game_dialog_max_width_pixels', 300)
            standard_threshold = getattr(self.mw, 'line_width_warning_threshold_pixels', 280)
            if global_max > 0:
                threshold = int(custom_w * (standard_threshold / global_max))
            else:
                threshold = custom_w
        else:
            # No explicit override: plugin window-kind layout > global settings
            from utils.utils import resolve_width_limits
            threshold, logical_limit = resolve_width_limits(
                string_meta, getattr(self.mw, 'current_game_rules', None),
                block_idx, string_idx,
                getattr(self.mw, 'line_width_warning_threshold_pixels', 280),
                getattr(self.mw, 'game_dialog_max_width_pixels', 300))
        return threshold, logical_limit

    def _get_block_file_for_mtime(self, block_idx: int) -> Optional[str]:
        """Internal helper to get the block file for mtime."""
        if not hasattr(self.mw, 'project_manager') or not self.mw.project_manager or not self.mw.project_manager.project:
            return None
        
        project_blocks = self.mw.project_manager.project.blocks
        block_map = getattr(self.mw, 'block_to_project_file_map', {})
        proj_b_idx = block_map.get(block_idx, block_idx)
        if proj_b_idx >= len(project_blocks):
            return None
            
        block = project_blocks[proj_b_idx]
        if block.metadata.get('is_archive_member'):
            archive_rel_path = block.metadata.get('archive_rel_path')
            if archive_rel_path:
                return self.mw.project_manager.get_absolute_path(archive_rel_path, is_translation=True)
                
        return self.mw.project_manager.get_absolute_path(block.translation_file, is_translation=True)

    def _get_cache_path(self) -> Optional[Path]:
        """Internal helper to get the cache path."""
        if hasattr(self.mw, 'project_manager') and self.mw.project_manager and self.mw.project_manager.project_dir:
            return Path(self.mw.project_manager.project_dir) / "issues_cache.json"
        return None

    def _save_issues_cache(self):
        """Internal helper to save issues cache."""
        cache_path = self._get_cache_path()
        if not cache_path:
            return
            
        try:
            blocks_mtimes = {}
            for block_idx in range(len(self.mw.data_store.data)):
                filepath = self._get_block_file_for_mtime(block_idx)
                if filepath and Path(filepath).exists():
                    blocks_mtimes[str(block_idx)] = Path(filepath).stat().st_mtime
                    
            problems_by_block = {}
            for key, problem_set in self.mw.data_store.problems_per_subline.items():
                b_idx, s_idx, sub_idx = key
                problems_by_block.setdefault(str(b_idx), []).append([s_idx, sub_idx, list(problem_set)])
                
            cache_data = {
                "app_version": APP_VERSION,
                "project_id": self.mw.project_manager.project.id if self.mw.project_manager.project else None,
                "settings": {
                    "cache_format_version": 2,
                    "rule_engine_version": ISSUE_RULE_ENGINE_VERSION,
                    "plugin_id": self.mw.current_game_rules.get_display_name() if self.mw.current_game_rules else None,
                    "game_dialog_max_width_pixels": getattr(self.mw, 'game_dialog_max_width_pixels', 300),
                    "line_width_warning_threshold_pixels": getattr(self.mw, 'line_width_warning_threshold_pixels', 280),
                    "default_font_file": getattr(self.mw, 'default_font_file', None),
                    "fonts_dir_path": getattr(self.mw, 'fonts_dir_path', None),
                    "font_map_names": sorted(getattr(self.mw, 'all_font_maps', None) or {}),
                    "detection_enabled": getattr(self.mw, 'detection_enabled', {}),
                    "default_tag_mappings": getattr(self.mw, 'default_tag_mappings', {}),
                    "icon_sequences": getattr(self.mw, 'icon_sequences', [])
                },
                "blocks_mtimes": blocks_mtimes,
                "problems": problems_by_block
            }
            
            atomic_write_json(cache_path, cache_data, indent=4, ensure_ascii=False)
                
            log_debug(f"Saved issues cache to {cache_path}")
        except Exception as e:
            log_error(f"Failed to save issues cache: {e}", exc_info=True)

    def _load_issues_cache(self) -> Optional[dict]:
        """Internal helper to load issues cache."""
        cache_path = self._get_cache_path()
        if not cache_path or not cache_path.exists():
            return None
            
        try:
            with cache_path.open('r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            log_error(f"Failed to load issues cache: {e}", exc_info=True)
            return None

    def analyze_text(self, block_idx: int, string_idx: int, text: str, original_text: Any = None) -> list:
        """The problems of ``text`` at one place as the scan finds them: one set of problem ids per subline.

        Changes nothing in the project; the scan stores the result, the To Review window only reads it."""
        analyzer = getattr(self.mw.current_game_rules, 'problem_analyzer', self.mw.current_game_rules)
        all_problems_for_string = []  # List of sets, one per subline
        with analyzer_string_context(analyzer, block_idx, string_idx):

            font_map_for_string = self.mw.helper.get_font_map_for_string(block_idx, string_idx)

            width_threshold_for_string, logical_hard_limit_for_string = self._get_string_thresholds(block_idx, string_idx)

            all_problems_for_string = [] # List of sets, one per subline

            if hasattr(analyzer, 'analyze_data_string'):
                all_problems_for_string = analyzer.analyze_data_string(text, font_map_for_string, width_threshold_for_string, logical_hard_limit_for_string)
            elif hasattr(analyzer, 'analyze_subline'):
                sublines = text.split('\n')
                for i, subline in enumerate(sublines):
                    next_subline = sublines[i+1] if i + 1 < len(sublines) else None
                    problems = analyzer.analyze_subline(
                        text=subline, next_text=next_subline, subline_number_in_data_string=i, qtextblock_number_in_editor=i,
                        is_last_subline_in_data_string=(i == len(sublines) - 1), editor_font_map=font_map_for_string,
                        editor_line_width_threshold=width_threshold_for_string,
                        full_data_string_text_for_logical_check=text,
                        logical_hard_limit=logical_hard_limit_for_string
                    )
                    all_problems_for_string.append(problems)

            # Check tag mismatch
            if original_text and hasattr(analyzer, "check_tags_mismatch"):
                if analyzer.check_tags_mismatch(original_text, text) is True:
                    tag_warning_id = getattr(analyzer.problem_ids, 'PROBLEM_TAG_WARNING', None)
                    if not tag_warning_id and isinstance(analyzer.problem_ids, dict):
                        tag_warning_id = analyzer.problem_ids.get('TAG', None)
                    if not tag_warning_id:
                        # Fallback
                        for pid in getattr(analyzer, 'problem_definitions', {}).keys():
                            if pid.endswith('_TAG_WARNING'):
                                tag_warning_id = pid
                                break

                    if tag_warning_id and isinstance(tag_warning_id, str):
                        if not all_problems_for_string:
                            all_problems_for_string = [set()]
                        if not isinstance(all_problems_for_string[0], set):
                            all_problems_for_string[0] = set(all_problems_for_string[0])
                        all_problems_for_string[0].add(tag_warning_id)
        return all_problems_for_string

    def _perform_issues_scan_for_block(self, block_idx: int, is_single_block_scan: bool = False, use_default_mappings_in_scan: bool = False,
                                       strings: Optional[range] = None):
        """Scan a block's strings for issues. ``strings``: only these (a quiet scan goes through a large block in
        slices); the block's old problems are cleared by the slice that starts at string 0."""
        if not self.mw.current_game_rules or not (0 <= block_idx < len(self.mw.data_store.data)):
            return

        if strings is None or strings.start == 0:
            keys_to_remove = [k for k in self.mw.data_store.problems_per_subline if k[0] == block_idx]
            for key in keys_to_remove:
                del self.mw.data_store.problems_per_subline[key]

        block_data = self.mw.data_store.data[block_idx]
        if not isinstance(block_data, list):
            return

        for string_idx in (strings if strings is not None else range(len(block_data))):
            text, _ = self.data_processor.get_current_string_text(block_idx, string_idx)
            if text is None: continue
            
            text = str(text)
            original_text = block_data[string_idx]
            
            all_problems_for_string = self.analyze_text(block_idx, string_idx, text, original_text)

            for i, problem_set in enumerate(all_problems_for_string):
                if problem_set:
                    self.mw.data_store.problems_per_subline[(block_idx, string_idx, i)] = problem_set

    # -----------------------------------------------------------------------
    # Async batched initial scan – runs in chunks so the UI never freezes
    # -----------------------------------------------------------------------
    _SCAN_BATCH_SIZE = 5   # blocks per timer tick
    _SCAN_TICK_SECONDS = 0.04   # a tick of a quiet scan stops after this long, so the window keeps painting
    _SCAN_SLICE_STRINGS = 25    # a quiet tick checks the clock after this many strings (a TP file holds 5000)
    _scan_string_cursor = 0     # quiet scan: the next string of the first pending block

    def _show_scan_progress_dialog(self, pending_scan_indices: list):
        """Internal helper to show scan progress dialog."""
        from PyQt6.QtWidgets import QApplication
        is_test = (
            app_mode.headless
            or not isinstance(QApplication.instance(), QApplication)
            or getattr(self.mw, 'is_testing', False)
        )
        covered_by_project_progress = bool(
            getattr(self.mw, '_startup_splash', None)
            or getattr(self.mw, '_project_loading_pending', False)
        )
        
        quiet = getattr(self, '_scan_quiet', False)
        if is_test or covered_by_project_progress or quiet:
            self._progress_dialog = None
        else:
            from PyQt6.QtWidgets import QWidget
            parent_widget = self.mw if isinstance(self.mw, QWidget) else None
            self._progress_dialog = QProgressDialog("Please wait, calculating issues...", "Cancel", 0, len(pending_scan_indices), parent_widget)
            self._progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
            self._progress_dialog.setMinimumDuration(0)
            self._progress_dialog.setValue(0)
            self._progress_dialog.show()
        
        # Save indices to scan
        self._scan_pending_indices = list(pending_scan_indices)
        self._scan_string_cursor = 0
        self._scan_total_count = len(pending_scan_indices)
        
        # Set up timer for chunked scanning
        self._scan_timer = QTimer()
        self._scan_timer.setSingleShot(True)
        self._scan_timer.timeout.connect(self._scan_next_batch)
        
        delay = 0 if is_test or covered_by_project_progress else (5 if quiet else 30)
        self._scan_timer.start(delay)

    def _perform_initial_silent_scan_all_issues(self, on_completed=None, force=False, quiet=False):
        """Start (or restart) an scan of all blocks, loading from cache if valid (unless force is True).

        quiet: no dialog; the scan runs in short ticks beside the open editor and reports in the status bar."""
        loader = getattr(getattr(self.mw, 'settings_manager', None), 'font_map_loader', None)
        if getattr(loader, 'preview_scan_running', False):
            # The plugin's preview fonts feed the width check: scan after they have loaded.
            loader.after_preview_fonts(lambda: self._perform_initial_silent_scan_all_issues(on_completed, force, quiet))
            return
        self._scan_completion_callback = on_completed
        self._scan_quiet = quiet
        if not self.mw.data_store.data:
            # Nothing to scan: the caller still waits for this scan to finish (a project with no blocks would hang).
            self.mw.data_store.problems_per_subline.clear()
            self._scan_completion_callback = None
            if on_completed is not None:
                on_completed()
            return

        # Cancel any in-progress scan
        if hasattr(self, '_scan_timer') and self._scan_timer is not None:
            self._scan_timer.stop()
            self._scan_timer = None
        if getattr(self, '_progress_dialog', None) is not None:
            # A restarted scan must not leave the old dialog open behind the new one.
            self._progress_dialog.close()
            self._progress_dialog = None

        if force:
            cache_path = self._get_cache_path()
            if cache_path and cache_path.exists():
                try:
                    cache_path.unlink()
                except Exception as exc:
                    log_debug(f"issue_scan_handler.IssueScanHandler._perform_initial_silent_scan_all_issues: ignored {exc!r}")
            cache = None
        else:
            cache = self._load_issues_cache()
        
        # Check if cache is valid globally
        cache_valid = False
        if cache:
            settings = cache.get("settings", {})
            cache_valid = (
                cache.get("app_version") == APP_VERSION
                and settings.get("cache_format_version") == 2
                and settings.get("rule_engine_version") == ISSUE_RULE_ENGINE_VERSION
                and settings.get("plugin_id") == (self.mw.current_game_rules.get_display_name() if self.mw.current_game_rules else None)
                and settings.get("game_dialog_max_width_pixels") == getattr(self.mw, 'game_dialog_max_width_pixels', 300)
                and settings.get("line_width_warning_threshold_pixels") == getattr(self.mw, 'line_width_warning_threshold_pixels', 280)
                and settings.get("default_font_file") == getattr(self.mw, 'default_font_file', None)
                and settings.get("fonts_dir_path") == getattr(self.mw, 'fonts_dir_path', None)
                and settings.get("font_map_names") == sorted(getattr(self.mw, 'all_font_maps', None) or {})
                and settings.get("detection_enabled") == getattr(self.mw, 'detection_enabled', {})
                and settings.get("default_tag_mappings") == getattr(self.mw, 'default_tag_mappings', {})
                and settings.get("icon_sequences") == getattr(self.mw, 'icon_sequences', [])
            )
            
        pending_scan_indices = []
        self.mw.data_store.problems_per_subline.clear()
        
        if cache_valid:
            cache_mtimes = cache.get("blocks_mtimes", {})
            cache_problems = cache.get("problems", {})
            
            for block_idx in range(len(self.mw.data_store.data)):
                filepath = self._get_block_file_for_mtime(block_idx)
                current_mtime = None
                if filepath and Path(filepath).exists():
                    current_mtime = Path(filepath).stat().st_mtime
                
                cached_mtime = cache_mtimes.get(str(block_idx))
                
                # If mtime matches, load problems from cache
                if current_mtime is not None and cached_mtime is not None and abs(current_mtime - cached_mtime) < 0.01:
                    block_problems = cache_problems.get(str(block_idx), [])
                    for s_idx, sub_idx, problem_list in block_problems:
                        self.mw.data_store.problems_per_subline[(block_idx, s_idx, sub_idx)] = set(problem_list)
                else:
                    pending_scan_indices.append(block_idx)
        else:
            pending_scan_indices = list(range(len(self.mw.data_store.data)))

        if not pending_scan_indices:
            log_info("Loaded all block issues from cache.")
            if hasattr(self.mw, 'ui_updater'):
                if hasattr(self.ui_updater, 'refresh_block_tree_indicators'):
                    self.ui_updater.refresh_block_tree_indicators()
                else:
                    self.ui_updater.populate_blocks()
            callback = self._scan_completion_callback
            self._scan_completion_callback = None
            if callback:
                callback()
            return

        log_info(f"Scanning {len(pending_scan_indices)} blocks for issues (not found or outdated in cache).")
        self._show_scan_progress_dialog(pending_scan_indices)

    def _scan_quiet_slices(self) -> None:
        """One tick of a quiet scan: slices of strings until the tick's time is up, resuming inside a block."""
        started = time.monotonic()
        data = self.mw.data_store.data
        while self._scan_pending_indices:
            block_idx = self._scan_pending_indices[0]
            block = data[block_idx] if block_idx < len(data) else None
            count = len(block) if isinstance(block, list) else 0
            stop = min(count, self._scan_string_cursor + self._SCAN_SLICE_STRINGS)
            if count:
                self._perform_issues_scan_for_block(block_idx, strings=range(self._scan_string_cursor, stop))
            if stop >= count:
                self._scan_pending_indices = self._scan_pending_indices[1:]
                self._scan_string_cursor = 0
            else:
                self._scan_string_cursor = stop
            if time.monotonic() - started >= self._SCAN_TICK_SECONDS:
                break

    def _scan_next_batch(self):
        """Process one batch of blocks and schedule the next batch."""
        if not hasattr(self, '_scan_pending_indices') or not self._scan_pending_indices:
            self._scan_timer = None
            if hasattr(self, '_progress_dialog') and self._progress_dialog:
                self._progress_dialog.close()
                self._progress_dialog = None
            callback = self._scan_completion_callback
            self._scan_completion_callback = None
            if callback:
                callback()
            return

        # Check if progress dialog was canceled
        if hasattr(self, '_progress_dialog') and self._progress_dialog and self._progress_dialog.wasCanceled():
            self._scan_pending_indices = []
            self._scan_timer = None
            self._progress_dialog = None
            self._scan_completion_callback = None
            log_info("Initial issue scan canceled by user.")
            return

        quiet = getattr(self, '_scan_quiet', False)
        if quiet:
            self._scan_quiet_slices()
        else:
            done = 0
            for block_idx in self._scan_pending_indices:
                if block_idx < len(self.mw.data_store.data):
                    self._perform_issues_scan_for_block(block_idx)
                done += 1
                if done >= self._SCAN_BATCH_SIZE:
                    break
            self._scan_pending_indices = self._scan_pending_indices[done:]
        if quiet and self._scan_pending_indices and getattr(self.mw, 'statusBar', None) is not None:
            self.mw.statusBar.showMessage(
                tr("Checking issues: {0} of {1} files", self._scan_total_count - len(self._scan_pending_indices),
                   self._scan_total_count))

        if hasattr(self, '_progress_dialog') and self._progress_dialog:
            completed = self._scan_total_count - len(self._scan_pending_indices)
            self._progress_dialog.setValue(completed)

        if self._scan_pending_indices:
            # Schedule next batch
            self._scan_timer = QTimer()
            self._scan_timer.setSingleShot(True)
            self._scan_timer.timeout.connect(self._scan_next_batch)
            
            from PyQt6.QtWidgets import QApplication
            is_test = app_mode.headless or not isinstance(QApplication.instance(), QApplication)
            delay = 0 if is_test else 30
            self._scan_timer.start(delay)
        else:
            self._scan_timer = None
            if hasattr(self, '_progress_dialog') and self._progress_dialog:
                self._progress_dialog.close()
                self._progress_dialog = None
            log_debug("Initial issue scan complete.")
            if quiet and getattr(self.mw, 'statusBar', None) is not None:
                self.mw.statusBar.clearMessage()
            # One pass over the tree for all blocks: a refresh per block walks every virtual folder each time.
            if hasattr(self.mw, 'ui_updater'):
                self.mw.ui_updater.refresh_block_tree_indicators()
            self._save_issues_cache()
            self.data_processor.schedule_autosave()
            callback = self._scan_completion_callback
            self._scan_completion_callback = None
            if callback:
                callback()

    def rescan_issues_for_single_block(self, block_idx: int = -1, show_message_on_completion: bool = True, use_default_mappings: bool = True):
        """Rescan issues for single block."""
        target_block_idx = block_idx if block_idx != -1 else self.mw.data_store.current_block_idx
        if target_block_idx == -1: return
        
        if target_block_idx == -2:
            unique_blocks = set()
            if hasattr(self.mw.data_store, 'chapter_mappings') and self.mw.data_store.chapter_mappings:
                for b_idx, s_idx in self.mw.data_store.chapter_mappings:
                    unique_blocks.add(b_idx)
            else:
                # Fallback: if we don't have chapter_mappings in data_store, we can retrieve them using the selected chapter ID
                chapter_id = getattr(self.mw.data_store, 'current_chapter_id', None)
                if chapter_id is not None:
                    composer = getattr(self.mw, "translation_handler", None)
                    if composer and hasattr(composer, "prompt_composer"):
                        client = composer.prompt_composer._get_mempalace_client()
                        if client:
                            wing_name = composer.prompt_composer._get_wing_name()
                            mappings = client.get_chapter_mappings(wing_name, chapter_id)
                            for m in mappings:
                                bmg_id = m.get("bmg_id")
                                indices = self.mw.list_selection_handler.resolve_bmg_id_to_indices(bmg_id)
                                if indices:
                                    unique_blocks.add(indices[0])

            # Scan all unique physical blocks included in the chapter
            for b_idx in unique_blocks:
                self._perform_issues_scan_for_block(b_idx)
                self.ui_updater.update_block_item_text_with_problem_count(b_idx)
            
            # Also update the chapter item itself in the tree
            self.ui_updater.update_block_item_text_with_problem_count(-2)
            
            if show_message_on_completion:
                QMessageBox.information(self.mw, tr('Scan Complete'), tr('Issue scan for chapter complete.'))
        else:
            self._perform_issues_scan_for_block(target_block_idx)
            self.ui_updater.update_block_item_text_with_problem_count(target_block_idx)
            
            if show_message_on_completion:
                QMessageBox.information(self.mw, tr('Scan Complete'), f"Issue scan for block {target_block_idx} complete.")
        
        # Save the updated issues cache
        self._save_issues_cache()
        self.data_processor.schedule_autosave()

    def rescan_all_tags(self):
        # Invalidate cache to force a full scan
        """Rescan all tags."""
        def show_completion():   # the scan has refreshed the tree by now
            QMessageBox.information(self.mw, tr('Scan Complete'), tr('Full issue scan complete.'))

        self._perform_initial_silent_scan_all_issues(on_completed=show_completion, force=True)

