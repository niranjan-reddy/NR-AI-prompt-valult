"""Application paths and configuration defaults."""

import os
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "ContextVault"
APP_AUTHOR = "ContextVault"
DATA_DIR = Path(user_data_dir(APP_NAME, APP_AUTHOR))
DATABASE_PATH = DATA_DIR / "contextvault.sqlite3"
GLOBAL_HOTKEY = "<alt>+<space>"
WEB_HOST = os.environ.get("CONTEXTVAULT_WEB_HOST", "127.0.0.1")
WEB_PORT = 8765
AUTO_PASTE = False
STYLESHEET_PATH = Path(__file__).parent / "desktop" / "styles.qss"