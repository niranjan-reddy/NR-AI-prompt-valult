"""System tray menu and application-level actions."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QStyle, QSystemTrayIcon

from contextvault.config import WEB_HOST, WEB_PORT
from contextvault.core.exporter import export_markdown
from contextvault.db.repository import SnippetRepository


class ContextVaultTray:
    """Keep the application available in the system tray."""

    def __init__(
        self,
        launcher: object,
        open_manager: Callable[[], None],
        repository: SnippetRepository,
        quit_application: Callable[[], None],
    ) -> None:
        self.launcher = launcher
        self.open_manager = open_manager
        self.repository = repository
        self.quit_application = quit_application
        self.icon = QSystemTrayIcon(QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        self.icon.setToolTip("ContextVault")
        menu = QMenu()
        self._add_action(menu, "Quick Launcher (Alt+Space)", self.launcher.toggle)
        self._add_action(menu, "Open Vault Manager", self.open_manager)
        self._add_action(menu, "Open Web Companion (localhost:8765)", self._open_web)
        self._add_action(menu, "Export Markdown Backup", self._export_backup)
        menu.addSeparator()
        self._add_action(menu, "Quit", self.quit_application)
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self._tray_activated)
        self.menu = menu

    @staticmethod
    def _add_action(menu: QMenu, text: str, callback: Callable[[], None]) -> QAction:
        action = menu.addAction(text)
        action.triggered.connect(callback)
        return action

    def show(self) -> None:
        self.icon.show()

    def hide(self) -> None:
        self.icon.hide()

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_manager()

    @staticmethod
    def _open_web() -> None:
        host = "127.0.0.1" if WEB_HOST in {"0.0.0.0", "::"} else WEB_HOST
        QDesktopServices.openUrl(QUrl(f"http://{host}:{WEB_PORT}"))

    def _export_backup(self) -> None:
        destination = QFileDialog.getExistingDirectory(None, "Export Markdown Backup")
        if not destination:
            return
        try:
            files = export_markdown(self.repository.list(), Path(destination))
            QMessageBox.information(None, "Backup exported", f"Exported {len(files)} Markdown files.")
        except OSError as exc:
            QMessageBox.critical(None, "Export failed", str(exc))