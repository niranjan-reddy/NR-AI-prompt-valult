"""Global hotkey integration that forwards activation to Qt's GUI thread."""

from PySide6.QtCore import QObject, Signal

from contextvault.config import GLOBAL_HOTKEY


class GlobalHotkey(QObject):
    """Manage a pynput hotkey whose callback is delivered through a Qt signal."""

    activated = Signal()

    def __init__(self, hotkey: str = GLOBAL_HOTKEY, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.hotkey = hotkey
        self._listener = None
        self.error: str | None = None

    def start(self) -> bool:
        """Start listening; return false with an explanatory error if unavailable."""
        if self._listener is not None:
            return True
        try:
            from pynput.keyboard import GlobalHotKeys

            self._listener = GlobalHotKeys({self.hotkey: self.activated.emit})
            self._listener.start()
            self.error = None
            return True
        except Exception as exc:  # Native input hooks can be unavailable on headless systems.
            self._listener = None
            self.error = str(exc)
            return False

    def stop(self) -> None:
        """Stop the pynput listener if it was started."""
        if self._listener is not None:
            self._listener.stop()
            self._listener = None