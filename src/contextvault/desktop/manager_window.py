"""Full vault management window with filters, editor, preview, and backups."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QCheckBox,
)

from contextvault.core.exporter import export_markdown
from contextvault.core.parser import extract_variables
from contextvault.db.models import Snippet
from contextvault.db.repository import SnippetRepository


class VaultManagerWindow(QMainWindow):
    """Edit and organize snippets in a three-pane management interface."""

    def __init__(
        self,
        repository: SnippetRepository,
        parent: QWidget | None = None,
        open_launcher: Callable[[], None] | None = None,
        quit_on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.repository = repository
        self._quit_on_close = quit_on_close
        self._current_id: int | None = None
        self._is_new = False
        self._dirty = False
        self._loading = False
        self._active_filter: tuple[str, str] | None = None
        self.setWindowTitle("ContextVault — Vault Manager")
        self.resize(1240, 760)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(splitter)

        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.addWidget(QLabel("Categories & Tags"))
        self.filters = QListWidget()
        self.filters.currentItemChanged.connect(self._filter_selected)
        sidebar_layout.addWidget(self.filters)
        splitter.addWidget(sidebar)

        middle = QWidget()
        middle_layout = QVBoxLayout(middle)
        middle_layout.addWidget(QLabel("Snippets"))
        self.snippet_list = QListWidget()
        self.snippet_list.currentItemChanged.connect(self._snippet_selected)
        middle_layout.addWidget(self.snippet_list)
        buttons = QHBoxLayout()
        self.add_button = QPushButton("New")
        self.add_button.clicked.connect(self._add_new)
        self.import_button = QPushButton("Import File…")
        self.import_button.clicked.connect(self.import_file)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.import_button)
        middle_layout.addLayout(buttons)
        splitter.addWidget(middle)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        details = QFormLayout()
        self.title_edit = QLineEdit()
        self.category_edit = QLineEdit()
        self.tags_edit = QLineEdit()
        self.favorite_check = QCheckBox("Favorite")
        details.addRow("Title", self.title_edit)
        details.addRow("Category", self.category_edit)
        details.addRow("Tags", self.tags_edit)
        details.addRow("", self.favorite_check)
        right_layout.addLayout(details)

        editor_splitter = QSplitter(Qt.Orientation.Vertical)
        editor_area = QWidget()
        editor_layout = QVBoxLayout(editor_area)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.addWidget(QLabel("Markdown content"))
        self.content_edit = QTextEdit()
        self.content_edit.textChanged.connect(self._content_changed)
        editor_layout.addWidget(self.content_edit)
        self.variables_label = QLabel("Variables: none")
        self.variables_label.setObjectName("variablesLabel")
        editor_layout.addWidget(self.variables_label)
        editor_splitter.addWidget(editor_area)
        preview_area = QWidget()
        preview_layout = QVBoxLayout(preview_area)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.addWidget(QLabel("Live preview"))
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)
        preview_layout.addWidget(self.preview)
        editor_splitter.addWidget(preview_area)
        right_layout.addWidget(editor_splitter, 1)

        actions = QHBoxLayout()
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self._save)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._delete)
        self.export_button = QPushButton("Export Vault…")
        self.export_button.clicked.connect(self.export_folder)
        self.launcher_button = QPushButton("Open Quick Launcher")
        self.launcher_button.setEnabled(open_launcher is not None)
        if open_launcher is not None:
            self.launcher_button.clicked.connect(open_launcher)
        actions.addWidget(self.save_button)
        actions.addWidget(self.delete_button)
        actions.addWidget(self.launcher_button)
        actions.addStretch()
        actions.addWidget(self.export_button)
        right_layout.addLayout(actions)
        splitter.addWidget(right)
        splitter.setSizes([200, 300, 740])

        for widget in (self.title_edit, self.category_edit, self.tags_edit):
            widget.textChanged.connect(self._mark_dirty)
        self.favorite_check.toggled.connect(self._mark_dirty)
        self._refresh_filters()
        self._refresh_snippets()

    def _mark_dirty(self, *_args: object) -> None:
        if not self._loading:
            self._dirty = True

    def _content_changed(self) -> None:
        if not self._loading:
            self._dirty = True
        content = self.content_edit.toPlainText()
        self.preview.setMarkdown(content)
        variables = extract_variables(content)
        self.variables_label.setText("Variables: " + (", ".join(variables) if variables else "none"))

    def _refresh_filters(self) -> None:
        current = self._active_filter
        self.filters.blockSignals(True)
        self.filters.clear()
        all_item = QListWidgetItem("All snippets")
        all_item.setData(Qt.ItemDataRole.UserRole, None)
        self.filters.addItem(all_item)
        snippets = self.repository.list()
        for category in sorted({snippet.category for snippet in snippets}):
            item = QListWidgetItem(category)
            item.setData(Qt.ItemDataRole.UserRole, ("category", category))
            self.filters.addItem(item)
        tags = sorted({tag.strip() for snippet in snippets for tag in snippet.tags.split(",") if tag.strip()})
        for tag in tags:
            item = QListWidgetItem(f"Tag: {tag}")
            item.setData(Qt.ItemDataRole.UserRole, ("tag", tag))
            self.filters.addItem(item)
        selected = 0
        for index in range(self.filters.count()):
            if self.filters.item(index).data(Qt.ItemDataRole.UserRole) == current:
                selected = index
                break
        self.filters.setCurrentRow(selected)
        self.filters.blockSignals(False)

    def _filter_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        self._active_filter = current.data(Qt.ItemDataRole.UserRole) if current else None
        self._refresh_snippets()

    def _refresh_snippets(self, select_id: int | None = None) -> None:
        snippets = self.repository.list()
        if self._active_filter is not None:
            kind, value = self._active_filter
            if kind == "category":
                snippets = [snippet for snippet in snippets if snippet.category == value]
            else:
                snippets = [snippet for snippet in snippets if value in {tag.strip() for tag in snippet.tags.split(",")}]
        self.snippet_list.blockSignals(True)
        self.snippet_list.clear()
        selected_row = -1
        for index, snippet in enumerate(snippets):
            item = QListWidgetItem(snippet.title)
            item.setData(Qt.ItemDataRole.UserRole, snippet.id)
            self.snippet_list.addItem(item)
            if snippet.id == select_id:
                selected_row = index
        if selected_row < 0 and snippets and not self._is_new:
            selected_row = 0
        self.snippet_list.setCurrentRow(selected_row)
        self.snippet_list.blockSignals(False)
        if selected_row >= 0:
            self._load_snippet(snippets[selected_row])
        elif not self._is_new:
            self._current_id = None
            self._clear_editor()

    def _snippet_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        snippet = self.repository.get(int(current.data(Qt.ItemDataRole.UserRole)))
        if snippet is None:
            return
        if self._dirty and not self._confirm_pending_edit():
            self.snippet_list.blockSignals(True)
            previous = next((i for i in range(self.snippet_list.count()) if self.snippet_list.item(i).data(Qt.ItemDataRole.UserRole) == self._current_id), -1)
            self.snippet_list.setCurrentRow(previous)
            self.snippet_list.blockSignals(False)
            return
        self._load_snippet(snippet)

    def _confirm_pending_edit(self) -> bool:
        if not self._dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save changes before continuing?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return self._save()
        if answer == QMessageBox.StandardButton.Discard:
            self._dirty = False
            return True
        return False

    def _load_snippet(self, snippet: Snippet) -> None:
        self._loading = True
        self._current_id = snippet.id
        self._is_new = False
        self.title_edit.setText(snippet.title)
        self.category_edit.setText(snippet.category)
        self.tags_edit.setText(snippet.tags)
        self.favorite_check.setChecked(snippet.is_favorite)
        self.content_edit.setPlainText(snippet.content)
        self._loading = False
        self._dirty = False
        self.delete_button.setEnabled(True)

    def _clear_editor(self) -> None:
        self._loading = True
        self.title_edit.clear()
        self.category_edit.setText("General")
        self.tags_edit.clear()
        self.favorite_check.setChecked(False)
        self.content_edit.clear()
        self._loading = False
        self._dirty = False
        self.delete_button.setEnabled(False)

    def _add_new(self) -> None:
        if not self._confirm_pending_edit():
            return
        self._is_new = True
        self._current_id = None
        self.snippet_list.clearSelection()
        self._clear_editor()
        self.title_edit.setText("New snippet")
        self._dirty = False
        self.title_edit.setFocus()

    def _save(self) -> bool:
        title = self.title_edit.text().strip()
        content = self.content_edit.toPlainText()
        if not title:
            QMessageBox.warning(self, "Title required", "Enter a title before saving.")
            return False
        try:
            if self._is_new or self._current_id is None:
                snippet = self.repository.create(
                    title,
                    content,
                    self.category_edit.text().strip() or "General",
                    self.tags_edit.text(),
                    self.favorite_check.isChecked(),
                )
            else:
                snippet = self.repository.update(
                    self._current_id,
                    title=title,
                    content=content,
                    category=self.category_edit.text().strip() or "General",
                    tags=self.tags_edit.text(),
                    is_favorite=self.favorite_check.isChecked(),
                )
            if snippet is None:
                return False
            self._is_new = False
            self._dirty = False
            self._current_id = snippet.id
            self._refresh_filters()
            self._refresh_snippets(snippet.id)
            return True
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))
            return False

    def _delete(self) -> None:
        if self._current_id is None:
            return
        if not self._confirm_pending_edit():
            return
        answer = QMessageBox.question(self, "Delete snippet", "Delete this snippet permanently?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.repository.delete(self._current_id):
            self._dirty = False
            self._current_id = None
            self._refresh_filters()
            self._refresh_snippets()

    def import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import prompt or guidelines",
            str(Path.home()),
            "Markdown and rules (*.md *.cursorrules);;All files (*)",
        )
        if not path:
            return
        try:
            source = Path(path)
            content = source.read_text(encoding="utf-8")
            if not self._confirm_pending_edit():
                return
            snippet = self.repository.create(source.stem, content, "Imported", [source.suffix.lstrip(".")])
            self._is_new = False
            self._dirty = False
            self._current_id = snippet.id
            self._refresh_filters()
            self._refresh_snippets(snippet.id)
        except (OSError, UnicodeError) as exc:
            QMessageBox.critical(self, "Import failed", str(exc))

    def export_folder(self) -> None:
        destination = QFileDialog.getExistingDirectory(self, "Export vault to Markdown", str(Path.home()))
        if not destination:
            return
        if not self._confirm_pending_edit():
            return
        try:
            files = export_markdown(self.repository.list(), destination)
            QMessageBox.information(self, "Export complete", f"Exported {len(files)} Markdown files.")
        except OSError as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._confirm_pending_edit():
            event.accept()
            if self._quit_on_close is not None:
                self._quit_on_close()
        else:
            event.ignore()