"""Assemble a Debian package around a Linux PyInstaller onedir distribution."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


PACKAGE_DEPENDENCIES = (
    "libc6",
    "libstdc++6",
    "libx11-6",
    "libx11-xcb1",
    "libxcb1",
    "libxcb-cursor0",
    "libxcb-icccm4",
    "libxcb-image0",
    "libxcb-keysyms1",
    "libxcb-randr0",
    "libxcb-render-util0",
    "libxcb-shape0",
    "libxcb-xfixes0",
    "libxcb-xinerama0",
    "libxcb-xkb1",
    "libxkbcommon0",
    "libxkbcommon-x11-0",
    "libxtst6",
    "libegl1",
    "libgl1",
    "libdbus-1-3",
    "wl-clipboard | xclip | xsel",
)


def create_deb(
    bundle_dir: Path,
    icon_path: Path,
    desktop_entry: Path,
    output_path: Path,
    version: str,
    architecture: str | None = None,
) -> Path:
    """Build a versioned .deb with a launcher, desktop entry, and icon."""
    executable = bundle_dir / "ContextVault"
    for path in (executable, icon_path, desktop_entry):
        if not path.is_file():
            raise FileNotFoundError(f"Required packaging input does not exist: {path}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+:~-]*", version):
        raise ValueError(f"Invalid Debian package version: {version}")

    dpkg_deb = shutil.which("dpkg-deb")
    if dpkg_deb is None:
        raise RuntimeError("dpkg-deb is required to create a Linux installer.")
    if architecture is None:
        dpkg = shutil.which("dpkg")
        if dpkg is None:
            raise RuntimeError("dpkg is required to detect the package architecture.")
        result = subprocess.run([dpkg, "--print-architecture"], check=True, text=True, capture_output=True)
        architecture = result.stdout.strip()
    if not architecture or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", architecture):
        raise ValueError(f"Invalid Debian package architecture: {architecture}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="contextvault-deb-") as temporary_directory:
        package_root = Path(temporary_directory) / "package"
        opt_dir = package_root / "opt" / "contextvault"
        launcher_path = package_root / "usr" / "bin" / "contextvault"
        icon_target = package_root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps" / "contextvault.png"
        desktop_target = package_root / "usr" / "share" / "applications" / "contextvault.desktop"
        control_dir = package_root / "DEBIAN"
        shutil.copytree(bundle_dir, opt_dir)
        icon_target.parent.mkdir(parents=True, exist_ok=True)
        desktop_target.parent.mkdir(parents=True, exist_ok=True)
        control_dir.mkdir(parents=True)
        shutil.copy2(icon_path, icon_target)
        shutil.copy2(desktop_entry, desktop_target)
        launcher_path.parent.mkdir(parents=True, exist_ok=True)
        launcher_path.write_text(
            "#!/bin/sh\nexec /opt/contextvault/ContextVault \"$@\"\n",
            encoding="utf-8",
        )
        launcher_path.chmod(0o755)
        control = (
            "Package: contextvault\n"
            f"Version: {version}\n"
            f"Architecture: {architecture}\n"
            f"Depends: {', '.join(PACKAGE_DEPENDENCIES)}\n"
            "Maintainer: ContextVault contributors\n"
            "Section: utils\n"
            "Priority: optional\n"
            "Description: Local-first prompt and context snippet vault\n"
            " Search, manage, and reuse prompt snippets from a desktop launcher.\n"
        )
        (control_dir / "control").write_text(control, encoding="utf-8")
        result = subprocess.run(
            [dpkg_deb, "--build", "--root-owner-group", str(package_root), str(output_path)],
            text=True,
            capture_output=True,
        )
        if result.returncode:
            raise RuntimeError(f"dpkg-deb failed: {result.stderr.strip()}")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True, help="PyInstaller onedir folder")
    parser.add_argument("--icon", type=Path, required=True, help="256x256 PNG application icon")
    parser.add_argument("--desktop-entry", type=Path, required=True, help="Linux desktop entry template")
    parser.add_argument("--output", type=Path, required=True, help="Destination .deb filename")
    parser.add_argument("--version", required=True, help="Debian package version")
    parser.add_argument("--architecture", help="dpkg architecture (detected when omitted)")
    arguments = parser.parse_args()
    try:
        output_path = create_deb(
            arguments.bundle,
            arguments.icon,
            arguments.desktop_entry,
            arguments.output,
            arguments.version,
            arguments.architecture,
        )
    except (FileNotFoundError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(f"Created {output_path}")


if __name__ == "__main__":
    main()