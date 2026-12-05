#!/usr/bin/env bash
set -euo pipefail
PREFIX="$HOME/.local"
rm -rf "$PREFIX/share/tahuti-app"
rm -f "$PREFIX/bin/tahuti" "$PREFIX/share/applications/tahuti.desktop" \
      "$PREFIX/share/icons/hicolor/scalable/apps/tahuti.svg"
echo "Tahuti removed. Your library and journal are kept in ~/.local/share/tahuti (delete it to reset)."
