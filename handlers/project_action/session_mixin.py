"""Project actions: restore the session and fill the block list after loading."""
import inspect
import os
from collections import Counter
from pathlib import Path

from utils import app_mode
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QMessageBox
from utils.logging_utils import log_info, log_warning
from core import formats
from core.i18n import tr
from handlers.project_action.load_worker import ProjectLoadWorker
from utils.thread_utils import safe_shutdown_thread


class SessionMixin:
    # True when the last populate failed (no project, or its files did not load). Callers read it in on_completed:
    # the argument alone cannot tell a failure from a restore that finished with state_restored False.
    _populate_failed: bool = False

    def _realign_session_translation(self) -> None:
        """A session written before the load fix holds one extra translation block for each project file that
        opens into no text block (Luigi's Mansion's .picoripi_disc), so every later translation sat a block too
        far. Drop those entries; the edits are keyed by text block and stay."""
        store = self.mw.data_store
        project = getattr(getattr(self.mw, 'project_manager', None), 'project', None)
        mapping = getattr(store, 'block_to_project_file_map', None)
        translated = store.edited_file_data
        if project is None or not isinstance(mapping, dict) or not translated or len(translated) == len(store.data):
            return
        per_file = Counter(int(index) for index in mapping.values())
        empty_files = sum(1 for index in range(len(project.blocks)) if not per_file[index])
        if len(translated) != len(store.data) + empty_files:
            return
        realigned, position = [], 0
        for index in range(len(project.blocks)):
            if per_file[index]:
                realigned.extend(translated[position:position + per_file[index]])
            position += per_file[index] or 1
        store.edited_file_data = realigned
        log_warning(f"Project session: dropped {empty_files} translation block(s) of files with no text block.",
                    category="file_ops")

    def _session_misses_project_blocks(self) -> bool:
        """The restored session knows fewer project files than the project has now (the folder sync added
        some) and holds no unsaved edits, so loading the files loses nothing."""
        store = self.mw.data_store
        project = getattr(getattr(self.mw, 'project_manager', None), 'project', None)
        mapping = getattr(store, 'block_to_project_file_map', None)
        if project is None or not isinstance(mapping, dict) or store.edited_data or getattr(store, "unsaved_changes", False):
            return False
        known = {int(index) for index in mapping.values()}
        return any(index not in known for index in range(len(project.blocks)))

    def _session_predates_plugin_code(self) -> bool:
        """The plugin's own code changed after the session was written and the session holds no edits:
        the blocks a file opens into may have changed (a new text group), and loading the files loses
        nothing."""
        store = self.mw.data_store
        project_dir = getattr(getattr(self.mw, 'project_manager', None), 'project_dir', None)
        rules = getattr(self.mw, 'current_game_rules', None)
        if not project_dir or rules is None or store.edited_data or getattr(store, "unsaved_changes", False):
            return False
        try:
            session = max(path.stat().st_mtime for path in Path(project_dir).glob(".picoripi_session*"))
            code = max(os.path.getmtime(inspect.getfile(cls)) for cls in type(rules).__mro__
                       if cls.__module__.startswith("plugins.") and cls.__module__ != "plugins.base_game_rules")
        except (OSError, TypeError, ValueError):
            return False
        return code > session

    def _load_reference(self, force: bool = False) -> None:
        """The reference translation needs the block names: the settings were read before the files.

        It also needs the plugin's state: a state-only read adds it later, so that read calls this with ``force``."""
        settings = getattr(getattr(self.mw, 'settings_manager', None), 'plugin_settings', None)
        if settings is not None:
            settings.load_reference(force=force)

    def _restore_project_session_fast_path(self, on_completed=None) -> bool:
        """Restore a project from the session checkpoint before starting the full loader."""
        if not hasattr(self.data_processor, 'load_session_file'):
            return False

        try:
            session_loaded = bool(self.data_processor.load_session_file())
        except Exception as e:
            log_warning(f"Project session restore failed before full load: {e}", category="file_ops")
            return False

        if not session_loaded:
            return False

        if not getattr(self.mw.data_store, 'data', None):
            log_warning(
                "Project session restored no block data; falling back to full project load.",
                category="file_ops"
            )
            return False

        self._realign_session_translation()

        if self._session_misses_project_blocks():
            log_warning("Project session predates files added to the project; loading the project files instead.",
                        category="file_ops")
            return False

        if self._session_predates_plugin_code():
            log_warning("Project session predates the game plugin's code; loading the project files instead.",
                        category="file_ops")
            return False

        if hasattr(self.mw.data_store, 'block_to_project_file_map'):
            self.mw.block_to_project_file_map = self.mw.data_store.block_to_project_file_map
        self._load_reference()

        self._ensure_project_compat_paths()

        if getattr(self.mw, 'project_manager', None):
            self.mw.project_manager.clear_archive_cache()

        if hasattr(self.mw, 'translation_handler') and self.mw.translation_handler:
            self.mw.translation_handler.load_progress_from_metadata()

        if hasattr(self.ui_updater, 'preview_updater'):
            self.ui_updater.preview_updater.schedule_pre_cache()

        if hasattr(self.ui_updater, 'update_statusbar_paths'):
            self.ui_updater.update_statusbar_paths()

        log_info("Project state restored from session checkpoint; skipped full project file load.")
        self._read_missing_plugin_state()
        if on_completed:
            on_completed(True)
        return True

    def _read_missing_plugin_state(self) -> None:
        """A session written before the plugin kept runtime state restores none (a 3DS manual project then knows no
        manual). Read the project files once on a worker for that state only; the restored strings and edits stay.
        When it arrives, the issues are scanned again and a custom preview redraws."""
        rules = self.mw.current_game_rules
        had_state = getattr(self.data_processor, "session_had_plugin_state", None)
        if rules is None or not callable(had_state) or had_state() or formats.export_state(rules) is None:
            return
        log_info("The session holds no plugin state; reading the project files for it.")
        formats.reset_state(rules)
        worker = ProjectLoadWorker(self.mw.project_manager, rules, state_only=True)

        def on_finished(result):
            if self._active_load_worker is not worker or self.mw.current_game_rules is not rules or not result:
                return
            formats.restore_state(rules, result.get('plugin_keys_backup'))
            # The reference was read before this state came back (a 3DS manual reference matches the manuals held).
            self._load_reference(force=True)
            scanner = getattr(self.mw, "issue_scan_handler", None)
            if scanner is not None:
                scanner._perform_initial_silent_scan_all_issues(force=True)
            preview = getattr(self.mw, "custom_preview_widget", None)
            if preview is not None:
                preview.refresh()

        self._active_load_worker = worker
        worker.finished_with_result.connect(on_finished)
        if app_mode.headless:
            worker.run()
        else:
            worker.start()


    def _close_windows_of_old_project(self) -> None:
        """A project close or switch: close every window that shows the old project (font editor, glossary,
        shared-translation review)."""
        self._close_font_editor_of_old_project()
        from components.collab_repo import session as shared_session
        from components.collab_repo.review_window import close_for
        close_for(self.mw)
        shared_session.changed(self.mw)        # the Shared Translation toolbar follows the open project

    def _close_font_editor_of_old_project(self) -> None:
        """A project is replaced or closed: the Font Editor window holds the fonts of the old one, so close it.

        Its own close asks about unsaved glyph edits; when the user cancels there, the window stays open as it was.
        """
        self._close_glossary_of_old_project()
        editor = getattr(self.mw, '_bfn_editor_window', None)
        if editor is None:
            return
        try:
            closed = editor.close()
        except RuntimeError:       # the Qt object is already gone
            closed = True
        if closed:
            self.mw._bfn_editor_window = None

    def _close_glossary_of_old_project(self) -> None:
        """The Glossary window shows the terms and lines of the old project, so a project switch closes it."""
        glossary = getattr(getattr(self.mw, "translation_handler", None), "glossary_handler", None)
        dialog = getattr(glossary, "dialog", None)
        if dialog is None:
            return
        try:
            dialog.close()
        except RuntimeError:       # the Qt object is already gone
            glossary.dialog = None

    def _block_updater(self):
        """The block tree's updater, or None (tests give the handler a stand-in UI updater)."""
        block_updater = getattr(self.ui_updater, "block_list_updater", None)
        try:
            from ui.updaters.block_list_updater import BlockListUpdater
        except ImportError:
            return None
        return block_updater if isinstance(block_updater, BlockListUpdater) else None

    def _stage_tree_build(self) -> None:
        """While the open dialog shows, the tree builds its virtual folders step by step and the dialog names each
        step: built in one go, the Story, Speakers and Windows folders of a large project froze the window for
        seconds. ``_close_open_dialog`` turns it off."""
        dialog = self._open_dialog
        block_updater = self._block_updater()
        if dialog is None or block_updater is None:
            return

        def report(text: str) -> None:
            if self._open_dialog is dialog:
                dialog.setLabelText(text)

        block_updater.stage_virtual_build(report)

    def _populate_blocks_from_project(self, on_completed=None) -> None:
        """Populate block list from current project and load data asynchronously."""
        opened_callback = on_completed

        def on_completed(state_restored):
            if opened_callback:
                opened_callback(state_restored)
            auto = getattr(self.mw, "shared_auto", None)
            if state_restored and auto is not None:
                auto.project_opened()          # a shared project: the quiet Get check and the toolbar

        self._populate_failed = False
        if not self.mw.project_manager or not self.mw.project_manager.project:
            self._close_open_dialog()
            self._populate_failed = True
            if on_completed:
                on_completed(False)
            return

        startup_loading = getattr(self.mw, '_startup_splash', None) is not None
        if startup_loading:
            self.mw._startup_loading_pending = True

        def wait_for_virtual_blocks(callback):
            block_updater = getattr(self.ui_updater, "block_list_updater", None)
            waiter = getattr(block_updater, "when_virtual_blocks_ready", None)
            try:
                from ui.updaters.block_list_updater import BlockListUpdater
                can_wait = isinstance(block_updater, BlockListUpdater)
            except ImportError:
                can_wait = False
            if can_wait and callable(waiter):
                waiter(callback)
            else:
                callback()

        def wait_for_restored_view(callback):
            def virtual_ready():
                block_updater = getattr(
                    self.ui_updater, "block_list_updater", None
                )
                waiter = getattr(block_updater, "when_tree_state_ready", None)
                try:
                    from ui.updaters.block_list_updater import BlockListUpdater
                    can_wait = isinstance(block_updater, BlockListUpdater)
                except ImportError:
                    can_wait = False
                if can_wait and callable(waiter):
                    waiter(callback)
                else:
                    callback()

            wait_for_virtual_blocks(virtual_ready)

        self._stage_tree_build()
        if self._restore_project_session_fast_path():
            self._report_startup(96, "Restoring virtual blocks…")

            def finish_cached_restore():
                self._close_open_dialog()
                self._report_startup(99, "Project view ready")
                if on_completed:
                    on_completed(True)
                if startup_loading:
                    self.mw.finish_startup_loading()

            wait_for_restored_view(finish_cached_restore)
            return

        block_updater = getattr(self.ui_updater, "block_list_updater", None)
        invalidator = getattr(block_updater, "invalidate_mempalace_story_cache", None)
        if callable(invalidator):
            invalidator()

        # Reset block/string selection state to avoid stale index issues
        self.mw.data_store.current_block_idx = -1
        self.mw.data_store.current_string_idx = -1

        # Clear current data
        self.mw.block_list_widget.clear()
        self.mw.data_store.data = []
        self.mw.data_store.edited_data = {}
        self.mw.data_store.block_names = {}
        self.mw.block_to_project_file_map = {} # Mapping data_block_idx -> project_block_idx

        # A plugin may keep what it learned from the files it loaded; start clean.
        formats.reset_state(self.mw.current_game_rules)

        # A load that still reads files must not deliver its result into the project opened after it.
        previous = getattr(self, "_active_load_worker", None)
        if isinstance(previous, QThread) and previous.isRunning():
            log_warning("ProjectActionHandler: a project load was still running; it is stopped.")
            safe_shutdown_thread(previous, previous, timeout_ms=2000)

        # Setup loading thread and progress dialog
        worker = ProjectLoadWorker(self.mw.project_manager, self.mw.current_game_rules)
        self.mw._project_loading_pending = True

        # The open from the Project Manager already shows its dialog; any other open gets one here.
        if self._open_dialog is None:
            self._begin_open_dialog()
        progress_dialog = self._open_dialog
        if progress_dialog:
            progress_dialog.setLabelText(tr("Loading project blocks…"))
            progress_dialog.setRange(0, len(worker.blocks) * 2)
            progress_dialog.setValue(0)

            def show_progress(current, total):
                half = total // 2   # the worker counts the source pass, then the translation pass
                progress_dialog.setLabelText(
                    tr("Reading source files: {0} of {1}", current, half) if current < half
                    else tr("Reading translations: {0} of {1}", current - half, half))
                progress_dialog.setValue(current)

            worker.progress.connect(show_progress)

        def on_finished(result):
            if self._active_load_worker is not worker:   # another create or open started since: not this view's data
                log_info("ProjectActionHandler: a superseded project load finished; its result is dropped.")
                return
            if not result:
                self.mw._project_loading_pending = False
                self._close_open_dialog()
                self._populate_failed = True
                if worker.error_occurred:
                    QMessageBox.critical(self.mw, tr('Load Error'), f"An error occurred while loading project files:\n{worker.error_occurred}")
                if on_completed:
                    on_completed(False)
                if startup_loading:
                    self.mw.finish_startup_loading()
                return

            if progress_dialog:
                progress_dialog.setLabelText(tr("Building virtual blocks…"))
                progress_dialog.setRange(0, 0)
            self._report_startup(95, "Building virtual blocks…")

            self.mw.data_store.data = result['data']
            self.mw.data_store.edited_file_data = result['edited_file_data']
            self.mw.data_store.block_names = result['block_names']
            self.mw.block_to_project_file_map = result['block_to_project_file_map']
            self.mw.data_store.block_to_project_file_map = result['block_to_project_file_map']
            self._load_reference()
            saved_mgr = getattr(self.mw, 'saved_translations_manager', None)
            if saved_mgr is not None:
                saved_mgr.series_memory = result.get('series_memory') or {}
                saved_mgr.series_neutral = result.get('series_neutral') or {}
                # the tag kinds of this game: the rows this game saves, and the series rows it may carry, use them
                getter = getattr(getattr(self.mw, 'current_game_rules', None), 'get_series_tag_map', None)
                saved_mgr.series_tag_map = getter() if callable(getter) else None
                saved_mgr.source_positions = result.get('source_positions') or {}

            # The state as it was after the source files, before the translations were parsed.
            formats.restore_state(self.mw.current_game_rules, result.get('plugin_keys_backup'))

            # Update paths for old-style save/load compatibility
            self._ensure_project_compat_paths()

            self.mw.project_manager.clear_archive_cache()

            if hasattr(self.mw, 'translation_handler') and self.mw.translation_handler:
                self.mw.translation_handler.load_progress_from_metadata()

            readiness = {"issues": True, "virtual": False, "finished": False}

            def finalize_project_view():
                if readiness["finished"] or not readiness["issues"] or not readiness["virtual"]:
                    return
                readiness["finished"] = True
                self.mw._project_loading_pending = False

                state_restored = False
                state = None
                if self.mw.project_manager and self.mw.project_manager.project_file_path:
                    p_path = str(self.mw.project_manager.project_file_path)
                    if self.mw.project_manager.project:
                        state = self.mw.project_manager.project.metadata.get("session_state")
                    if not state:
                        state = self.mw.settings_manager.session_state.get_state_for_file(p_path)
                    if state and (state.get("selected_id") or state.get("expanded_ids")):
                        log_info(f"Restoring project UI state for {p_path}")
                        state_restored = True

                def complete_ready_view():
                    self._close_open_dialog()
                    defer_startup_finish = False
                    if on_completed:
                        defer_startup_finish = on_completed(state_restored) is False
                    if startup_loading and not defer_startup_finish:
                        self._report_startup(99, "Finalizing the project view…")
                        self.mw.finish_startup_loading()

                if state_restored:
                    block_updater = getattr(
                        self.ui_updater, "block_list_updater", None
                    )
                    try:
                        from ui.updaters.block_list_updater import BlockListUpdater
                        can_wait = isinstance(block_updater, BlockListUpdater)
                    except ImportError:
                        can_wait = False
                    if can_wait:
                        self.ui_updater.apply_tree_state(
                            state, on_completed=complete_ready_view
                        )
                    else:
                        self.ui_updater.apply_tree_state(state)
                        complete_ready_view()
                else:
                    complete_ready_view()

            scanner = getattr(self.mw, "issue_scan_handler", None)
            try:
                from handlers.issue_scan_handler import IssueScanHandler
                wait_for_issue_scan = isinstance(scanner, IssueScanHandler)
            except ImportError:
                wait_for_issue_scan = False
            if scanner and hasattr(scanner, "_perform_initial_silent_scan_all_issues"):
                if wait_for_issue_scan and app_mode.headless:   # tests open and check at once
                    readiness["issues"] = False

                    def issues_ready():
                        readiness["issues"] = True
                        finalize_project_view()

                    scanner._perform_initial_silent_scan_all_issues(on_completed=issues_ready)
                elif wait_for_issue_scan:   # a window: the editor opens now, the scan goes on in short ticks
                    scanner._perform_initial_silent_scan_all_issues(quiet=True)
                else:
                    scanner._perform_initial_silent_scan_all_issues()

            if hasattr(self.data_processor, '_autosave_session'):
                self.data_processor._autosave_session(force=True)

            # Pre-cache preview data for all blocks
            if hasattr(self.ui_updater, 'preview_updater'):
                self.ui_updater.preview_updater.schedule_pre_cache()

            # Update UI
            self._stage_tree_build()
            self.ui_updater.populate_blocks()
            self.ui_updater.update_statusbar_paths()

            def virtual_ready():
                readiness["virtual"] = True
                finalize_project_view()

            wait_for_virtual_blocks(virtual_ready)

        # Store worker reference to prevent garbage collection
        self._active_load_worker = worker
        worker.finished_with_result.connect(on_finished)
        if startup_loading:
            def report_worker_progress(current, total):
                ratio = current / max(1, total)
                phase = "Reading original blocks…" if ratio < 0.5 else "Reading translated blocks…"
                self._report_startup(75 + int(ratio * 20), phase)
            worker.progress.connect(report_worker_progress)

        if app_mode.headless:
            worker.run()
        else:
            worker.start()

