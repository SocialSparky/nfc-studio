#!/usr/bin/env bash
set -e

rm -f "$HOME/.local/bin/nfc-studio" \
      "$HOME/.local/share/applications/nfc-studio.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/nfc-studio.svg"

update-desktop-database "$HOME/.local/share/applications/" 2>/dev/null || true
gtk-update-icon-cache -q -t -f "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Removed local NFC Studio installation."
