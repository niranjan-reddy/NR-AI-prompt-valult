#!/usr/bin/env bash
set -euo pipefail

repository_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repository_root"

if [[ "$(uname -s)" != "Linux" ]]; then
    printf 'Linux installers must be built on Linux.\n' >&2
    exit 1
fi
for command_name in dpkg dpkg-deb; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        printf 'Required command not found: %s\n' "$command_name" >&2
        exit 1
    fi
done

python="${PYTHON:-python3}"
version="${CONTEXTVAULT_VERSION:-1.0.0}"
architecture="$(dpkg --print-architecture)"
QT_QPA_PLATFORM=offscreen "$python" -m pytest -q
"$python" build/make_icon.py --output build/ContextVault.png
"$python" -m PyInstaller --noconfirm --clean build/ContextVault.spec
"$python" build/package_deb.py \
    --bundle dist/ContextVault \
    --icon build/ContextVault.png \
    --desktop-entry build/ContextVault.desktop \
    --output "build/output/ContextVault-${version}-${architecture}.deb" \
    --version "$version" \
    --architecture "$architecture"