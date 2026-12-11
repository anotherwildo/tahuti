#!/usr/bin/env bash
# Install Tahuti for the current user on Fedora, Debian/Ubuntu or Arch.
set -euo pipefail
cd "$(dirname "$0")"

PREFIX="$HOME/.local"
APPDIR="$PREFIX/share/tahuti-app"
VENV="$APPDIR/venv"

# Install the system packages with whichever package manager this distro uses.
# (Anything a distro doesn't have is installed from PyPI into the app's own
# environment below instead.)
install_system_packages() {
  if command -v dnf >/dev/null; then
    sudo dnf install -y python3 python3-pip python3-pyside6 python3-pypdf google-noto-sans-hebrew-fonts
  elif command -v apt-get >/dev/null; then
    sudo apt-get update -q
    sudo apt-get install -y python3-venv python3-pip fonts-noto-core
    for p in python3-pyside6.qtwidgets python3-pypdf; do sudo apt-get install -y "$p" 2>/dev/null || true; done
  elif command -v pacman >/dev/null; then
    sudo pacman -S --needed --noconfirm python python-pip pyside6 python-pypdf noto-fonts
  else
    echo "Couldn't find dnf, apt or pacman. Install Python 3 with venv and pip yourself, then run this again."
  fi
}

echo "==> Installing system packages (needs sudo)…"
install_system_packages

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
