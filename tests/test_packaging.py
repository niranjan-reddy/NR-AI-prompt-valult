"""Regression tests for the Windows packaging assets."""

from pathlib import Path
import subprocess
import sys

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_pyinstaller_spec_builds_windowed_onedir_and_collects_resources():
    spec = (PROJECT_ROOT / "build" / "ContextVault.spec").read_text(encoding="utf-8")

    assert 'PACKAGE_ROOT / "main.py"' in spec
    assert 'PACKAGE_ROOT / "desktop" / "styles.qss"' in spec
    assert 'PACKAGE_ROOT / "web" / "templates"' in spec
    assert 'console=False' in spec
    assert 'name="ContextVault"' in spec
    assert "COLLECT(" in spec
    assert 'collect_submodules("pynput.keyboard")' in spec
    assert 'collect_submodules("uvicorn")' in spec


def test_icon_generator_writes_multisize_ico(tmp_path):
    icon_path = tmp_path / "assets" / "ContextVault.ico"
    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "build" / "make_icon.py"),
            "--output",
            str(icon_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    assert icon_path.is_file()
    with Image.open(icon_path) as icon:
        assert icon.format == "ICO"
        expected_sizes = {(size, size) for size in (16, 32, 48, 256)}
        assert expected_sizes.issubset(icon.info["sizes"])
    assert "Created" in result.stdout


def test_installer_and_build_script_include_optional_tasks_and_fail_fast_steps():
    installer = (PROJECT_ROOT / "build" / "installer.iss").read_text(encoding="utf-8")
    build_script = (PROJECT_ROOT / "build" / "build_windows.ps1").read_text(encoding="utf-8")

    assert "OutputBaseFilename=ContextVault-Setup-v1.0.0" in installer
    assert "Name: \"desktopicon\"" in installer
    assert "Name: \"startup\"" in installer
    assert "Software\\Microsoft\\Windows\\CurrentVersion\\Run" in installer
    assert "uninsdeletevalue" in installer
    assert '"-m", "pytest"' in build_script
    assert '"build/make_icon.py"' in build_script
    assert '"-m", "PyInstaller"' in build_script
    assert "installer.iss" in build_script
    assert "throw \"Command failed" in build_script


def test_gitignore_excludes_generated_outputs_without_ignoring_build_sources():
    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "/build/ContextVault.ico" in gitignore
    assert "/build/output/" in gitignore
    assert "/build/ContextVault/" in gitignore
    assert "*.db" in gitignore
    for source_file in (
        "build/ContextVault.spec",
        "build/installer.iss",
        "build/build_windows.ps1",
        "build/make_icon.py",
    ):
        assert (PROJECT_ROOT / source_file).is_file()
        assert source_file not in gitignore


def test_readme_documents_local_and_github_windows_builds():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    workflow = PROJECT_ROOT / ".github" / "workflows" / "windows-installer.yml"
    workflow_text = workflow.read_text(encoding="utf-8")

    assert "build\\build_windows.ps1" in readme
    assert "build/output/ContextVault-Setup-v1.0.0.exe" in readme
    assert "Windows GitHub Actions workflow" in readme
    assert "workflow_dispatch:" in workflow_text
    assert 'runs-on: windows-latest' in workflow_text
    assert "build_windows.ps1" in workflow_text
    assert "build/output/ContextVault-Setup-v1.0.0.exe" in workflow_text
    assert "dist/ContextVault/" in workflow_text