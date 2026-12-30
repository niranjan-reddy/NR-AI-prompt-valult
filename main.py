"""Convenient source-checkout entry point for ContextVault."""

import sys
from pathlib import Path

SOURCE_DIRECTORY = Path(__file__).parent / "src"
if str(SOURCE_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIRECTORY))

from contextvault.main import main


if __name__ == "__main__":
    main()
