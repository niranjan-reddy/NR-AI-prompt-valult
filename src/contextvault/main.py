"""Application entry point for ContextVault."""

import sys
import threading

import uvicorn
from PySide6.QtWidgets import QApplication

from contextvault.config import STYLESHEET_PATH, WEB_HOST, WEB_PORT
from contextvault.db.repository import SnippetRepository
from contextvault.desktop.hotkey import GlobalHotkey
from contextvault.desktop.launcher import QuickLauncher
from contextvault.desktop.manager_window import VaultManagerWindow
from contextvault.desktop.tray import ContextVaultTray
from contextvault.web.server import create_app


def main() -> None:
    """Start the Qt desktop UI and local web companion."""
    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName("ContextVault")
    application.setQuitOnLastWindowClosed(False)
    try:
        application.setStyleSheet(STYLESHEET_PATH.read_text(encoding="utf-8"))
    except OSError:
        pass

    repository = SnippetRepository()
    launcher = QuickLauncher(repository)
    manager = VaultManagerWindow(repository)

    web_server = uvicorn.Server(
        uvicorn.Config(create_app(repository), host=WEB_HOST, port=WEB_PORT, log_level="warning")
    )
    web_thread = threading.Thread(target=web_server.run, name="ContextVault-Web", daemon=True)
    web_thread.start()

    tray = ContextVaultTray(launcher, manager.show, repository, application.quit)
    tray.show()
    hotkey = GlobalHotkey()
    hotkey.activated.connect(launcher.toggle)
    hotkey.start()
    application.aboutToQuit.connect(hotkey.stop)
    application.aboutToQuit.connect(lambda: setattr(web_server, "should_exit", True))

    application.exec()
    tray.hide()


if __name__ == "__main__":
    main()