"""Tests for the Debian package builder."""

import shutil
import subprocess

import pytest
from PIL import Image

from build import package_deb
from build.make_icon import create_png


@pytest.fixture
def package_inputs(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    executable = bundle / "ContextVault"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    icon = tmp_path / "contextvault.png"
    Image.new("RGBA", (256, 256), (20, 30, 40, 255)).save(icon)
    desktop_entry = tmp_path / "contextvault.desktop"
    desktop_entry.write_text(
        "[Desktop Entry]\nType=Application\nName=ContextVault\nExec=/usr/bin/contextvault\n",
        encoding="utf-8",
    )
    return bundle, icon, desktop_entry


def test_create_png_generates_a_linux_desktop_icon(tmp_path):
    output = create_png(tmp_path / "icons" / "contextvault.png")

    with Image.open(output) as icon:
        assert icon.format == "PNG"
        assert icon.size == (256, 256)


def test_create_deb_contains_launcher_bundle_icon_and_desktop_file(tmp_path, package_inputs):
    if shutil.which("dpkg-deb") is None:
        pytest.skip("dpkg-deb is not installed")
    bundle, icon, desktop_entry = package_inputs
    output = tmp_path / "output" / "ContextVault-1.0.0-amd64.deb"

    result = package_deb.create_deb(bundle, icon, desktop_entry, output, "1.0.0", "amd64")

    assert result == output
    control = subprocess.run(
        ["dpkg-deb", "--field", str(output)], check=True, text=True, capture_output=True
    ).stdout
    assert "Package: contextvault" in control
    assert "Version: 1.0.0" in control
    assert "Architecture: amd64" in control
    assert "wl-clipboard | xclip | xsel" in control
    contents = subprocess.run(
        ["dpkg-deb", "--contents", str(output)], check=True, text=True, capture_output=True
    ).stdout
    assert "./usr/bin/contextvault" in contents
    assert "./opt/contextvault/ContextVault" in contents
    assert "./usr/share/icons/hicolor/256x256/apps/contextvault.png" in contents
    assert "./usr/share/applications/contextvault.desktop" in contents


def test_create_deb_reports_missing_dpkg_deb(tmp_path, package_inputs, monkeypatch):
    monkeypatch.setattr(package_deb.shutil, "which", lambda _command: None)
    bundle, icon, desktop_entry = package_inputs

    with pytest.raises(RuntimeError, match="dpkg-deb is required"):
        package_deb.create_deb(bundle, icon, desktop_entry, tmp_path / "package.deb", "1.0.0", "amd64")


def test_create_deb_rejects_missing_bundle_executable(tmp_path, package_inputs):
    bundle, icon, desktop_entry = package_inputs
    (bundle / "ContextVault").unlink()

    with pytest.raises(FileNotFoundError, match="Required packaging input"):
        package_deb.create_deb(bundle, icon, desktop_entry, tmp_path / "package.deb", "1.0.0", "amd64")


def test_create_deb_rejects_invalid_package_version(tmp_path, package_inputs):
    bundle, icon, desktop_entry = package_inputs

    with pytest.raises(ValueError, match="Invalid Debian package version"):
        package_deb.create_deb(bundle, icon, desktop_entry, tmp_path / "package.deb", "../1.0.0", "amd64")