# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir configuration for ContextVault."""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules


BUILD_DIR = Path(SPECPATH).resolve()
PROJECT_ROOT = BUILD_DIR.parent
SOURCE_ROOT = PROJECT_ROOT / "src"
PACKAGE_ROOT = SOURCE_ROOT / "contextvault"
TEMPLATE_ROOT = PACKAGE_ROOT / "web" / "templates"

datas = [(str(PACKAGE_ROOT / "desktop" / "styles.qss"), "contextvault/desktop")]
datas.extend(
    (str(path), str(path.relative_to(SOURCE_ROOT).parent))
    for path in TEMPLATE_ROOT.rglob("*")
    if path.is_file()
)

hiddenimports = [
    *collect_submodules("pynput.keyboard"),
    *collect_submodules("pynput._util"),
    *collect_submodules("uvicorn"),
]

a = Analysis(
    [str(PACKAGE_ROOT / "main.py")],
    pathex=[str(SOURCE_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ContextVault",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(BUILD_DIR / "ContextVault.ico") if sys.platform == "win32" else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="ContextVault",
)