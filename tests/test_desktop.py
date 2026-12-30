"""Headless tests for core desktop workflows."""

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from contextvault.db.repository import SnippetRepository
from contextvault.desktop.launcher import QuickLauncher
from contextvault.desktop.manager_window import VaultManagerWindow


@pytest.fixture(scope="session")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def repository(tmp_path):
    return SnippetRepository(tmp_path / "desktop.sqlite3")


def test_launcher_search_fills_variables_copies_and_counts_usage(
    qt_app, repository, monkeypatch
):
    import pyperclip

    snippet = repository.create("Deployment Prompt", "Deploy {{project}} to {{region}}")
    copied = []
    monkeypatch.setattr(pyperclip, "copy", copied.append)
    launcher = QuickLauncher(repository)

    launcher.search_input.setText("region")

    assert launcher.results.count() == 1
    assert launcher._selected.id == snippet.id
    assert set(launcher._variables) == {"project", "region"}
    launcher._variables["project"].setText("ContextVault")
    launcher._variables["region"].setText("west")
    launcher.copy_selected()

    assert copied == ["Deploy ContextVault to west"]
    assert repository.get(snippet.id).usage_count == 1
    assert not launcher.isVisible()
    launcher.close()


def test_manager_creates_and_updates_snippets(qt_app, repository):
    manager = VaultManagerWindow(repository)
    manager._add_new()
    manager.title_edit.setText("Manager-created")
    manager.category_edit.setText("Notes")
    manager.tags_edit.setText("one, two")
    manager.content_edit.setPlainText("Review {{change}}")

    assert manager._save()
    created = repository.get(manager._current_id)
    assert created.title == "Manager-created"
    assert created.category == "Notes"
    assert manager.variables_label.text() == "Variables: change"
    assert "Review" in manager.preview.toPlainText()

    manager.title_edit.setText("Updated title")
    assert manager._save()
    assert repository.get(created.id).title == "Updated title"
    manager.close()


def test_manager_opens_launcher_manually(qt_app, repository):
    opened = []
    manager = VaultManagerWindow(repository, open_launcher=lambda: opened.append(True))

    assert manager.launcher_button.isEnabled()
    manager.launcher_button.click()

    assert opened == [True]
    manager.close()


def test_manager_quits_application_when_closed_without_tray(qt_app, repository):
    quit_requests = []
    manager = VaultManagerWindow(repository, quit_on_close=lambda: quit_requests.append(True))

    manager.close()

    assert quit_requests == [True]


def test_manager_filters_by_category_and_tag_and_deletes(qt_app, repository, monkeypatch):
    target = repository.create("Filtered item", "Content", "Client", ["priority", "work"])
    repository.create("Other item", "Content", "Personal", ["home"])
    manager = VaultManagerWindow(repository)

    category_item = next(
        manager.filters.item(index)
        for index in range(manager.filters.count())
        if manager.filters.item(index).data(256) == ("category", "Client")
    )
    manager._filter_selected(category_item, None)
    assert [manager.snippet_list.item(i).data(256) for i in range(manager.snippet_list.count())] == [target.id]

    tag_item = next(
        manager.filters.item(index)
        for index in range(manager.filters.count())
        if manager.filters.item(index).data(256) == ("tag", "priority")
    )
    manager._filter_selected(tag_item, category_item)
    assert [manager.snippet_list.item(i).data(256) for i in range(manager.snippet_list.count())] == [target.id]

    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes)
    manager._delete()
    assert repository.get(target.id) is None
    manager.close()


def test_manager_imports_guidelines_and_exports_markdown(qt_app, repository, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    guidelines = tmp_path / ".junie" / "guidelines.md"
    guidelines.parent.mkdir()
    guidelines.write_text("# Team rules\nUse type hints.", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_args: (str(guidelines), ""))
    manager = VaultManagerWindow(repository)

    manager.import_file()

    imported = repository.get(manager._current_id)
    assert imported.title == "guidelines"
    assert imported.category == "Imported"
    assert imported.content == "# Team rules\nUse type hints."

    destination = tmp_path / "manager-export"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_args: str(destination))
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    manager.export_folder()
    assert (destination / "guidelines.md").exists()
    manager.close()


def test_web_tray_url_uses_loopback_for_wildcard_bind(monkeypatch):
    from contextvault.desktop import tray as tray_module

    opened_urls = []
    monkeypatch.setattr(tray_module, "WEB_HOST", "0.0.0.0")
    monkeypatch.setattr(
        tray_module.QDesktopServices,
        "openUrl",
        lambda url: opened_urls.append(url.toString()),
    )

    tray_module.ContextVaultTray._open_web()

    assert opened_urls == ["http://127.0.0.1:8765"]