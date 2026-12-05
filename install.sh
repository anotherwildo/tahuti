#!/usr/bin/env bash
# Install Tahuti for the current user on Fedora (KDE Plasma or any desktop).
set -euo pipefail
cd "$(dirname "$0")"

PREFIX="$HOME/.local"
APPDIR="$PREFIX/share/tahuti-app"
VENV="$APPDIR/venv"

echo "==> Installing system packages (needs sudo)…"
sudo dnf install -y python3 python3-pip python3-pyside6 python3-pypdf google-noto-sans-hebrew-fonts

echo "==> Creating app environment in $VENV"
mkdir -p "$APPDIR"
python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet .

echo "==> Adding launcher, menu entry and icon"
mkdir -p "$PREFIX/bin" "$PREFIX/share/applications" "$PREFIX/share/icons/hicolor/scalable/apps"
ln -sf "$VENV/bin/tahuti" "$PREFIX/bin/tahuti"
install -m644 data/tahuti.desktop "$PREFIX/share/applications/tahuti.desktop"
sed -i "s|^Exec=tahuti|Exec=$PREFIX/bin/tahuti|" "$PREFIX/share/applications/tahuti.desktop"
install -m644 tahuti/icons/tahuti.svg "$PREFIX/share/icons/hicolor/scalable/apps/tahuti.svg"
update-desktop-database "$PREFIX/share/applications" 2>/dev/null || true
kbuildsycoca6 >/dev/null 2>&1 || true

echo
echo "Done. Launch \"Tahuti\" from the application menu, or run: tahuti"
