"""Skip/replace, jump, and block/string navigation."""
from __future__ import annotations

from PyQt6.QtWidgets import QApplication
from utils.thread_utils import single_shot
from PyQt6.QtCore import Qt, QTimer

from dialogs.search.search_utils import adjust_replacement_case
from utils.search_text import raw_tag_query, suggest_smart_translation


class ReplaceMixin:
    """Skip/replace, jump, and block/string navigation."""

    def _navigate_to_block_and_string(self, block_idx: int, string_idx: int):
        if block_idx is None or string_idx is None:
            return

        main_window = self._find_main_window()
        if not main_window:
            return

        if main_window.data_store.current_block_idx != block_idx:
            from PyQt6.QtWidgets import QTreeWidgetItemIterator
            iterator = QTreeWidgetItemIterator(main_window.block_list_widget)
            found_item = None
            while iterator.value():
                item = iterator.value()
                if item.data(0, Qt.ItemDataRole.UserRole) == block_idx and item.data(0, Qt.ItemDataRole.UserRole + 10) is None:
                    found_item = item
                    break
                iterator += 1

            if found_item:
                main_window.block_list_widget.setCurrentItem(found_item)
                single_shot(80, main_window.block_list_widget, lambda: main_window.list_selection_handler.select_string_by_absolute_index(string_idx))
        else:
            main_window.list_selection_handler.select_string_by_absolute_index(string_idx)

        def apply_focus():
            if hasattr(main_window, 'edited_text_edit') and main_window.edited_text_edit:
                main_window.edited_text_edit.setFocus(Qt.FocusReason.OtherFocusReason)
            elif hasattr(main_window, 'original_text_edit') and main_window.original_text_edit:
                main_window.original_text_edit.setFocus(Qt.FocusReason.OtherFocusReason)
            main_window.raise_()
            main_window.activateWindow()

        QTimer.singleShot(120, apply_focus)

    def jump_to_item_from_list(self, item):
        modifiers = QApplication.keyboardModifiers()
        if bool(modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)):
            return

        clicked_index = self.matches_list.row(item)
        if clicked_index != self.current_item_index:
            self.clear_current_item_highlight()
            self.current_item_index = clicked_index
            self.show_current_item(from_click=True)

            if clicked_index < len(self.items_to_review):
                _, _, _, line_idx = self.items_to_review[clicked_index]
                if self.line_numbers and line_idx < len(self.line_numbers):
                    b_idx = self.block_indices[line_idx] if (hasattr(self, 'block_indices') and self.block_indices and line_idx < len(self.block_indices)) else self.block_idx
                    self._navigate_to_block_and_string(b_idx, self.line_numbers[line_idx])

    def skip_match(self):
        self.go_to_next_item()

    def _replacement_for(self, word: str) -> str:
        """What replaces the matched ``word``. A tag alias the user types (``{F:Link}``) is stored as the game tag.
        With Fuzzy on, a match that is another form of the query word keeps its ending the way the glossary's
        replace does (``suggest_smart_translation``: the matched form's ending is kept when the stems line up;
        otherwise the plain replacement)."""
        main_window = self._find_main_window()
        replacement = raw_tag_query(self.replace_input.text(), getattr(main_window, 'default_tag_mappings', None))
        query = self.find_input.text()
        if self.fuzzy_checkbox.isChecked() and replacement and word.lower() != query.lower():
            inflected = suggest_smart_translation(word, query, replacement)
            if inflected != word:
                replacement = inflected
        return adjust_replacement_case(word, replacement, self.match_case_replace_checkbox.isChecked())

    def replace_match(self):
        if self.current_item_index >= len(self.items_to_review):
            return

        start, end, word, line_idx = self.items_to_review[self.current_item_index]
        adjusted_replacement = self._replacement_for(word)

        self.current_text = self.current_text[:start] + adjusted_replacement + self.current_text[end:]
        self.text_edit.setPlainText(self.current_text)
        self._apply_zebra_striping()

        length_diff = len(adjusted_replacement) - len(word)
        self.items_to_review.pop(self.current_item_index)
        for i in range(self.current_item_index, len(self.items_to_review)):
            s, e, w, l = self.items_to_review[i]
            self.items_to_review[i] = (s + length_diff, e + length_diff, w, l)

        self.pre_highlight_all_matches()
        self.show_current_item()

    def replace_all_matches(self):
        if not self.items_to_review:
            return

        self._apply_replacements([self._replacement_for(word) for _, _, word, _ in self.items_to_review])

    def replace_with_wizard(self):
        """Walk every match in the glossary's update screen: see the string, edit the replacement, apply or skip.
        The screen works on the project's own strings (whole, not one line); the search list is rebuilt when it closes."""
        if not self.items_to_review:
            return
        from components.glossary_translation_update_dialog import GlossaryTranslationUpdateDialog
        from core.glossary_manager import GlossaryOccurrence
        self.save_changes_to_project()
        main_window = self._find_main_window()
        mappings = getattr(main_window, 'default_tag_mappings', None)
        occurrences, seen = [], set()
        for _start, _end, _word, line_idx in self.items_to_review:
            b_idx = self.block_indices[line_idx] if self.block_indices else self.block_idx
            key = (b_idx, self.line_numbers[line_idx] if self.line_numbers else line_idx)
            if key not in seen:
                seen.add(key)
                occurrences.append(GlossaryOccurrence(None, key[0], key[1], 0, 0, 0, ""))
        processor = main_window.data_processor

        def original(occ):
            return processor._get_string_from_source(
                occ.block_idx, occ.string_idx, main_window.data_store.data, "original_for_translation") or ""

        def current(occ):
            return processor.get_current_string_text(occ.block_idx, occ.string_idx)[0] or ""

        def apply(occ, text):
            processor.update_edited_data(occ.block_idx, occ.string_idx, text, skip_ui_refresh=True)
            store = main_window.data_store
            if store.physical_block_idx == occ.block_idx and store.current_string_idx == occ.string_idx:
                main_window.ui_updater.update_text_views()
            main_window.ui_updater.update_block_item_text_with_problem_count(occ.block_idx)

        self._wizard_dialog = GlossaryTranslationUpdateDialog(
            parent=self, term=self.find_input.text(),
            old_translation=raw_tag_query(self.find_input.text(), mappings),
            new_translation=raw_tag_query(self.replace_input.text(), mappings),
            occurrences=occurrences, get_original_text=original, get_current_translation=current,
            apply_translation=apply,
            navigate_to=lambda occ: self._navigate_to_block_and_string(occ.block_idx, occ.string_idx))
        self._wizard_dialog.finished.connect(lambda *_: self.perform_search())
        self._wizard_dialog.show()

    def _apply_replacements(self, replacements) -> None:
        """Apply ``replacements`` (one per match, None = leave it) and keep the unreplaced matches at their new offsets."""
        order = sorted(range(len(self.items_to_review)), key=lambda i: self.items_to_review[i][0])
        text, shift, kept = self.current_text, 0, []
        for i in order:
            start, end, word, line_idx = self.items_to_review[i]
            new = replacements[i]
            if new is None:
                kept.append((start + shift, end + shift, word, line_idx))
                continue
            text = text[:start + shift] + new + text[end + shift:]
            shift += len(new) - (end - start)
        self.current_text = text
        self.text_edit.setPlainText(text)
        self.items_to_review[:] = kept
        self.current_item_index = 0
        self.pre_highlight_all_matches()
        self.show_current_item()

    def _on_item_double_click(self, item):
        index = self.matches_list.row(item)
        if index < len(self.items_to_review):
            _, _, _, line_idx = self.items_to_review[index]
            if self.line_numbers and line_idx < len(self.line_numbers):
                b_idx = self.block_indices[line_idx] if (hasattr(self, 'block_indices') and self.block_indices and line_idx < len(self.block_indices)) else self.block_idx
                self._navigate_to_block_and_string(b_idx, self.line_numbers[line_idx])

    def _on_text_double_click(self, event):
        cursor = self.text_edit.cursorForPosition(event.pos())
        block_number = cursor.blockNumber()

        if hasattr(self.text_edit, 'custom_line_numbers') and self.text_edit.custom_line_numbers:
            if block_number < len(self.text_edit.custom_line_numbers):
                string_number = self.text_edit.custom_line_numbers[block_number]
                target_block_number = block_number
                if string_number is None:
                    for i in range(block_number - 1, -1, -1):
                        if i < len(self.text_edit.custom_line_numbers):
                            if self.text_edit.custom_line_numbers[i] is not None:
                                string_number = self.text_edit.custom_line_numbers[i]
                                target_block_number = i
                                break
                if string_number is not None:
                    b_idx = self.block_indices[target_block_number] if (hasattr(self, 'block_indices') and self.block_indices and target_block_number < len(self.block_indices)) else self.block_idx
                    self._navigate_to_block_and_string(b_idx, string_number - 1)

        from PyQt6.QtWidgets import QPlainTextEdit
        QPlainTextEdit.mouseDoubleClickEvent(self.text_edit, event)
