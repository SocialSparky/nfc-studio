#!/usr/bin/env bash
set -e

mkdir -p "$HOME/.local/bin" \
         "$HOME/.local/share/applications" \
         "$HOME/.local/share/icons/hicolor/scalable/apps"

cp nfc_studio.py "$HOME/.local/bin/nfc-studio"
chmod +x "$HOME/.local/bin/nfc-studio"
cp nfc-studio.svg "$HOME/.local/share/icons/hicolor/scalable/apps/nfc-studio.svg"

cat << DESKTOP > "$HOME/.local/share/applications/nfc-studio.desktop"
[Desktop Entry]
Version=1.0
Type=Application
Name=NFC Studio
Comment=Read, write, format, and backup NFC cards and stickers
Exec=/usr/bin/python3 $HOME/.local/bin/nfc-studio
Icon=nfc-studio
Terminal=false
Categories=Utility;
StartupNotify=false
DESKTOP

update-desktop-database "$HOME/.local/share/applications/" 2>/dev/null || true
gtk-update-icon-cache -q -t -f "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Installed NFC Studio to ~/.local/bin/nfc-studio"
echo "Make sure pcscd.socket is enabled: sudo systemctl enable --now pcscd.socket"
