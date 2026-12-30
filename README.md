# ContextVault

ContextVault is a local-first prompt and context snippet vault for Windows and Linux, with native-source setup instructions for BSD. It keeps reusable AI instructions in a searchable SQLite database and makes the same vault available through a desktop launcher, a management window, and an optional browser companion.

## Features

- **Spotlight launcher:** press `Alt+Space` to search snippets instantly with SQLite FTS5; use arrow keys to select a result and `Enter` to copy it.
- **Template variables:** snippets can contain `{{project}}`-style placeholders; ContextVault prompts for their values before rendering.
- **Vault manager:** create, edit, filter, favorite, and delete snippets; preview Markdown and detect variables while editing.
- **Import and export:** import `.junie/guidelines.md` or `.cursorrules` as a snippet, and export the vault as individual Markdown files.
- **System tray:** when a tray is available, keep the app in the background, open the manager or web companion, and export a Markdown backup. Without a tray, the manager opens on startup and closing it exits the app.
- **Web companion:** use the shared vault at `http://127.0.0.1:8765` from a desktop or mobile browser on the local machine.
- **Local-first storage:** SQLite uses WAL mode and FTS5. Data is stored in the per-user directory selected by `platformdirs` (see `src/contextvault/config.py`); it is not uploaded to a ContextVault service.

The launcher copies rendered text to the clipboard. Automatic paste into the previously focused application is disabled by default (`AUTO_PASTE = False` in `src/contextvault/config.py`). The global shortcut is configurable through `GLOBAL_HOTKEY` in that file.

## Architecture

```mermaid
flowchart LR
    User[User] --> Desktop[PySide6 desktop UI]
    User --> Browser[Browser / HTMX UI]
    Desktop --> Launcher[Quick launcher]
    Desktop --> Manager[Vault manager]
    Desktop --> Tray[System tray and hotkey]
    Desktop --> WebThread[FastAPI + Uvicorn background thread]
    Browser --> WebThread
    Launcher --> Repository[Snippet repository]
    Manager --> Repository
    WebThread --> Repository
    Repository --> SQLite[(SQLite WAL + FTS5)]
    Parser[Template parser] --> Launcher
    Parser --> WebThread
```

The desktop and web companion share one `SnippetRepository` instance in the running desktop process and the same SQLite database. The web server binds to loopback by default. To allow trusted devices on the local network to connect, set `CONTEXTVAULT_WEB_HOST=0.0.0.0` before launching ContextVault. **LAN mode has no authentication and uses plain HTTP**: only enable it on a trusted network, and do not forward the port to the public internet. Browser clipboard APIs may be restricted over LAN HTTP; the companion provides a manual-copy fallback.

## Keyboard shortcuts

| Shortcut | Context | Action |
| --- | --- | --- |
| `Alt+Space` | Global | Toggle the quick launcher (default; configurable in `config.py`) |
| `Up` / `Down` | Quick launcher | Move the selected result |
| `Enter` | Quick launcher | Render the selected snippet and copy it to the clipboard |
| `Esc` | Quick launcher | Hide the launcher |

## Development setup in PyCharm

1. Install Python 3.12 or newer and clone/open this repository in PyCharm.
2. Select the repository root as the project directory and configure a Python 3.12 virtual environment as the project interpreter.
3. Open PyCharm's terminal in the project root and install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. Create a Python run configuration for the root `main.py`, with the working directory set to the repository root. Start the application with `python main.py`.
5. Run the tests from the project root with `python -m pytest -q`. `pytest.ini` configures imports from `src/`.

The UI can be tested without a display on supported development environments with `QT_QPA_PLATFORM=offscreen python -m pytest -q`. Global input hooks and native tray behavior should be validated on the target desktop; the quick launcher is also available from the manager when a global hotkey is unavailable.

## Linux installer and build

The Linux workflow builds a native x86-64 onedir application and Debian package on Ubuntu 22.04. Install the downloaded `.deb` on a compatible Debian or Ubuntu system with:

```bash
sudo apt install ./ContextVault-1.0.0-amd64.deb
```

The package installs the app-menu entry and `contextvault` command; `apt` resolves the required Qt/X11 libraries and a clipboard helper for X11 or Wayland. It preserves the per-user vault data when removed. The tray is used when available; otherwise ContextVault opens the manager directly. `pynput` global shortcuts work best on X11 and may be restricted by Wayland; use **Open Quick Launcher** in the manager when the global shortcut is unavailable.

Build locally on a Linux system with `dpkg`/`dpkg-deb` and Python 3.12 or newer:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
PYTHON=.venv/bin/python CONTEXTVAULT_VERSION=1.0.0 bash build/build_linux.sh
```

The script runs the tests, generates the Linux PNG icon, builds `dist/ContextVault/`, and creates `build/output/ContextVault-1.0.0-<architecture>.deb`. Build on the oldest Linux baseline you intend to support; the resulting PyInstaller bundle is native to its build architecture and is not a BSD installer.

### BSD source setup

There is no Linux `.deb` for BSD. Install a Python version and matching native PySide6/Qt packages from the target BSD distribution's package manager or ports collection, then expose those system packages inside a virtual environment and install the remaining runtime dependencies:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-runtime.txt
.venv/bin/python main.py
```

`requirements-runtime.txt` intentionally excludes PySide6 and PyInstaller so the OS-provided Qt binding can be used without building Qt or requiring Linux packaging tools. BSD runtime support is not covered by CI; the available Qt platform plugins and global-input backend depend on the specific BSD release and desktop session.

## Windows build and installer

The build requires Windows, Python 3.12+, the project dependencies, and Inno Setup 6. The installer compiler can be on `PATH` or supplied explicitly.

```powershell
python -m pip install -r requirements.txt
.\build\build_windows.ps1
```

If `ISCC.exe` is not on `PATH` or in a standard Inno Setup 6 installation location, pass its path:

```powershell
.\build\build_windows.ps1 -InnoSetupCompiler "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
```

The script runs the full test suite, creates `build/ContextVault.ico`, builds the single-directory application into `dist/ContextVault/`, then compiles `build/output/ContextVault-Setup-v1.0.0.exe`. The installer offers optional Desktop shortcut and Windows startup tasks. The startup task adds a per-user entry under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`; uninstall removes that entry. User vault data is intentionally retained when the app is uninstalled.

To run only the application build after generating the icon, use `python -m PyInstaller --noconfirm --clean build/ContextVault.spec`. The distribution is an onedir build: keep all files in `dist/ContextVault/` together when moving or testing it.

### Build from GitHub Actions

The **Windows installer** workflow (`.github/workflows/windows-installer.yml`) runs on a `v*` tag or can be started manually from the repository's **Actions** tab using **Run workflow**. It installs the Python dependencies and Inno Setup 6, runs the same tests and packaging script used by local developers, and publishes two artifacts: the setup executable and the complete onedir application folder. Download the installer artifact to install ContextVault, or use the onedir artifact to validate or distribute the unpackaged application.

### Developer build checklist

1. Make changes and run `python -m pytest -q` from the repository root.
2. On Windows, install Python 3.12+, install the dependencies from `requirements.txt`, and install Inno Setup 6.
3. Run `.\build\build_windows.ps1`; if Inno Setup is not auto-detected, pass `-InnoSetupCompiler` with the full path to `ISCC.exe`.
4. Confirm the installer exists at `build/output/ContextVault-Setup-v1.0.0.exe` and test-install it in a Windows account. Check both optional installer tasks and verify uninstall removes its startup registration while retaining user data.

The application build is Windows-native: a Linux PyInstaller build produces Linux artifacts, not a Windows installer. Use Windows locally or the Windows GitHub Actions workflow for Windows artifacts. Generated icons, PyInstaller output, test caches, and local SQLite files are excluded by `.gitignore`; packaging source files under `build/` remain versioned.

## Project layout

```text
src/contextvault/        Application, database, core, desktop, and web code
tests/                   Pytest coverage
build/                   PyInstaller spec, icon generator, and installer scripts
main.py                  Source-checkout application entry point
```

See [CHANGELOG.md](CHANGELOG.md) for release notes and [LICENSE](LICENSE) for license terms.