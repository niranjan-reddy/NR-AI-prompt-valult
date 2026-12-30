"""Tests for desktop startup wiring without opening native windows or sockets."""

import pytest

from contextvault import main as main_module


@pytest.mark.parametrize("has_system_tray", [True, False])
def test_main_starts_ui_components_and_daemon_web_server(tmp_path, monkeypatch, has_system_tray):
    events = []

    class Signal:
        def __init__(self):
            self.callbacks = []

        def connect(self, callback):
            self.callbacks.append(callback)

    class Application:
        instance_value = None

        @classmethod
        def instance(cls):
            return cls.instance_value

        def __init__(self, _args):
            type(self).instance_value = self
            self.aboutToQuit = Signal()

        def setApplicationName(self, name):
            events.append(("app-name", name))

        def setQuitOnLastWindowClosed(self, value):
            events.append(("quit-on-last-window", value))

        def setStyleSheet(self, _stylesheet):
            events.append(("stylesheet", True))

        def quit(self):
            events.append(("quit", True))

        def exec(self):
            events.append(("exec", True))
            for callback in self.aboutToQuit.callbacks:
                callback()
            return 0

    class Repository:
        pass

    class Launcher:
        def toggle(self):
            events.append(("launcher-toggle", True))

    class Manager:
        def __init__(self, _repository, open_launcher, quit_on_close):
            self.open_launcher = open_launcher
            self.quit_on_close = quit_on_close

        def show(self):
            events.append(("manager-show", True))

    class Hotkey:
        def __init__(self):
            self.activated = Signal()

        def start(self):
            events.append(("hotkey-start", True))

        def stop(self):
            events.append(("hotkey-stop", True))

    class Tray:
        def __init__(self, _launcher, _open_manager, _repository, _quit):
            pass

        def show(self):
            events.append(("tray-show", True))

        def hide(self):
            events.append(("tray-hide", True))

    class SystemTrayIcon:
        @staticmethod
        def isSystemTrayAvailable():
            return has_system_tray

    class WebServer:
        def __init__(self, config):
            self.config = config
            self.should_exit = False

        def run(self):
            events.append(("web-run", True))

    class Thread:
        def __init__(self, target, name, daemon):
            self.target = target
            events.append(("thread", name, daemon))

        def start(self):
            self.target()

    stylesheet = tmp_path / "styles.qss"
    stylesheet.write_text("QWidget {}", encoding="utf-8")
    monkeypatch.setattr(main_module, "QApplication", Application)
    monkeypatch.setattr(main_module, "QSystemTrayIcon", SystemTrayIcon)
    monkeypatch.setattr(main_module, "SnippetRepository", Repository)
    monkeypatch.setattr(main_module, "QuickLauncher", lambda _repository: Launcher())
    managers = []

    def create_manager(repository, **kwargs):
        manager = Manager(repository, **kwargs)
        managers.append(manager)
        return manager

    monkeypatch.setattr(main_module, "VaultManagerWindow", create_manager)
    monkeypatch.setattr(main_module, "GlobalHotkey", Hotkey)
    monkeypatch.setattr(main_module, "ContextVaultTray", Tray)
    monkeypatch.setattr(main_module, "STYLESHEET_PATH", stylesheet)
    monkeypatch.setattr(main_module.threading, "Thread", Thread)
    monkeypatch.setattr(main_module.uvicorn, "Config", lambda *_args, **kwargs: kwargs)
    monkeypatch.setattr(main_module.uvicorn, "Server", WebServer)

    main_module.main()

    assert ("thread", "ContextVault-Web", True) in events
    assert ("web-run", True) in events
    assert main_module.WEB_HOST == "127.0.0.1"
    assert main_module.WEB_PORT == 8765
    assert ("hotkey-start", True) in events
    assert managers[0].open_launcher
    if has_system_tray:
        assert ("tray-show", True) in events
        assert managers[0].quit_on_close is None
        assert ("manager-show", True) not in events
    else:
        assert ("manager-show", True) in events
        assert managers[0].quit_on_close == Application.instance_value.quit
        assert ("tray-show", True) not in events
        assert ("quit-on-last-window", True) in events
    assert ("hotkey-stop", True) in events
    assert (("tray-hide", True) in events) == has_system_tray