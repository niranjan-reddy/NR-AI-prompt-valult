"""Spotlight-style snippet search, variable fill, and clipboard injection."""

from __future__ import annotations

import ctypes
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFormLayout,
    QFrame,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from contextvault.config import AUTO_PASTE
from contextvault.core.parser import extract_variables, render_template
from contextvault.db.models import Snippet
from contextvault.db.repository import SnippetRepository


class _SearchInput(QLineEdit):
    """Search field that routes launcher navigation keys to its owner."""

    command = Signal(str)

    def keyPressEvent(self, event: Any) -> None:
        if event.key() == Qt.Key_Escape:
            self.command.emit("escape")
            return
        if event.key() == Qt.Key_Down:
            self.command.emit("down")
            return
        if event.key() == Qt.Key_Up:
            self.command.emit("up")
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.command.emit("enter")
            return
        super().keyPressEvent(event)


class QuickLauncher(QWidget):
    """Frameless top-level window for quickly finding and pasting snippets."""

    def __init__(self, repository: SnippetRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.repository = repository
        self._selected: Snippet | None = None
        self._variables: dict[str, QLineEdit] = {}
        self._target_window: int | None = None
        self.setObjectName("quickLauncher")
        self.setFixedWidth(680)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        heading = QLabel("ContextVault")
        heading.setObjectName("launcherHeading")
        layout.addWidget(heading)

        self.search_input = _SearchInput()
        self.search_input.setPlaceholderText("Search prompts and context…")
        self.search_input.command.connect(self._handle_command)
        self.search_input.textChanged.connect(self.refresh_results)
        layout.addWidget(self.search_input)
        escape_shortcut = QShortcut(QKeySequence(Qt.Key_Escape), self)
        escape_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        escape_shortcut.activated.connect(self.hide)

        self.results = QListWidget()
        self.results.setObjectName("launcherResults")
        self.results.setMaximumHeight(300)
        self.results.currentItemChanged.connect(self._selection_changed)
        self.results.itemActivated.connect(lambda _item: self.copy_selected())
        layout.addWidget(self.results)

        self.variables_panel = QFrame()
        self.variables_panel.setObjectName("variablePanel")
        self.variables_layout = QFormLayout(self.variables_panel)
        self.variables_layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(self.variables_panel)

        controls = QVBoxLayout()
        self.auto_paste = QCheckBox("Paste into the previously focused window after copying")
        self.auto_paste.setChecked(AUTO_PASTE)
        self.auto_paste.toggled.connect(self._update_action_text)
        controls.addWidget(self.auto_paste)
        self.action_button = QPushButton("Copy to Clipboard")
        self.action_button.clicked.connect(self.copy_selected)
        controls.addWidget(self.action_button)
        layout.addLayout(controls)
        self.status_label = QLabel("↑ / ↓ select · Enter copy · Esc close")
        self.status_label.setObjectName("launcherStatus")
        layout.addWidget(self.status_label)

        self.refresh_results()

    def toggle(self) -> None:
        """Show or hide the launcher and focus its search field."""
        if self.isVisible():
            self.hide()
            return
        self._target_window = self._foreground_window()
        self._center_on_screen()
        self.refresh_results()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search_input.selectAll()

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.move(screen.availableGeometry().center() - self.rect().center())

    @staticmethod
    def _foreground_window() -> int | None:
        if hasattr(ctypes, "windll"):
            try:
                return int(ctypes.windll.user32.GetForegroundWindow())
            except (AttributeError, OSError):
                return None
        return None

    def refresh_results(self, query: str | None = None) -> None:
        """Refresh results immediately from the repository's FTS5 index."""
        text = self.search_input.text() if query is None else query
        snippets = self.repository.search(text, limit=30) if text.strip() else self.repository.list(limit=30)
        previous_id = self._selected.id if self._selected else None
        self.results.clear()
        selected_row = 0
        for index, snippet in enumerate(snippets):
            item = QListWidgetItem(f"{snippet.title}   ·   {snippet.category}")
            item.setData(Qt.ItemDataRole.UserRole, snippet.id)
            self.results.addItem(item)
            if snippet.id == previous_id:
                selected_row = index
        if snippets:
            self.results.setCurrentRow(selected_row)
        else:
            self._selected = None
            self._set_variables(None)
            self.status_label.setText("No matching snippets")

    def _selection_changed(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            self._selected = None
            self._set_variables(None)
            return
        self._selected = self.repository.get(int(current.data(Qt.ItemDataRole.UserRole)))
        self._set_variables(self._selected)

    def _set_variables(self, snippet: Snippet | None) -> None:
        while self.variables_layout.count():
            item = self.variables_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._variables.clear()
        names = extract_variables(snippet.content) if snippet else []
        for name in names:
            field = QLineEdit()
            field.setPlaceholderText(name.replace("_", " ").title())
            field.textChanged.connect(lambda _text: self._update_action_text())
            field.returnPressed.connect(self.copy_selected)
            self.variables_layout.addRow(name.replace("_", " ").title(), field)
            self._variables[name] = field
        self.variables_panel.setVisible(bool(names))
        self._update_action_text()

    def _update_action_text(self) -> None:
        self.action_button.setText("Copy & Paste" if self.auto_paste.isChecked() else "Copy to Clipboard")

    def _handle_command(self, command: str) -> None:
        if command == "escape":
            self.hide()
        elif command in ("down", "up"):
            current = max(0, self.results.currentRow())
            delta = 1 if command == "down" else -1
            self.results.setCurrentRow(min(max(0, current + delta), self.results.count() - 1))
        elif command == "enter":
            self.copy_selected()

    def copy_selected(self) -> None:
        """Render the selected prompt, copy it, then optionally paste it."""
        if self._selected is None:
            return
        try:
            values = {name: field.text() for name, field in self._variables.items()}
            text = render_template(self._selected.content, values)
            try:
                import pyperclip

                pyperclip.copy(text)
            except Exception:
                QApplication.clipboard().setText(text)
            self.repository.increment_usage(self._selected.id)
        except Exception as exc:
            self.status_label.setText(f"Could not copy snippet: {exc}")
            return
        target = self._target_window
        should_paste = self.auto_paste.isChecked()
        self.hide()
        if should_paste:
            QTimer.singleShot(180, lambda: self._paste_into_target(target))

    @staticmethod
    def _paste_into_target(target: int | None) -> None:
        """Restore the prior Windows window and send Ctrl+V after the hide delay."""
        try:
            if target and hasattr(ctypes, "windll"):
                ctypes.windll.user32.SetForegroundWindow(target)
            from pynput.keyboard import Controller, Key

            keyboard = Controller()
            keyboard.press(Key.ctrl)
            keyboard.press("v")
            keyboard.release("v")
            keyboard.release(Key.ctrl)
        except Exception:
            # Clipboard content is already available if native input injection is blocked.
            return