"""The Build ROM window: which target, which step (two lines, wraps), a bar and the time, each on its own line.

The window keeps one size for the whole run; Cancel (or Esc / the close box) asks to stop, and the run closes the
window when it ends.
"""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QProgressBar, QVBoxLayout

from core.i18n import tr

WIDTH = 560


class BuildRunDialog(QDialog):
    cancel_requested = pyqtSignal()

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        self.target_label = QLabel(self)
        self.step_label = QLabel(self)
        self.step_label.setWordWrap(True)
        self.step_label.setFixedHeight(self.step_label.fontMetrics().lineSpacing() * 2 + 2)
        self.bar = QProgressBar(self)
        self.bar.setRange(0, 100)
        self.time_label = QLabel(self)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        buttons.rejected.connect(self.reject)
        for widget in (self.target_label, self.step_label, self.bar, self.time_label, buttons):
            layout.addWidget(widget)
        self.show_state("", tr("Building..."), 0, "")
        self.setFixedSize(max(WIDTH, self.sizeHint().width()), self.sizeHint().height())

    def show_state(self, target: str, step: str, percent: int, time_text: str) -> None:
        self.target_label.setText(target)
        self.step_label.setText(step)
        self.bar.setValue(max(0, min(100, int(percent))))
        self.time_label.setText(time_text)

    def reject(self) -> None:
        """Cancel asks to stop; the window stays until the run ends."""
        self.cancel_requested.emit()
