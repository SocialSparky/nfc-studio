#!/usr/bin/env bash
set -e

VERSION="${1:-1.5.0}"
PKG="nfc-studio_${VERSION}_all"

rm -rf "$PKG" "${PKG}.deb"
mkdir -p "$PKG/DEBIAN" \
         "$PKG/usr/bin" \
         "$PKG/usr/share/applications" \
         "$PKG/usr/share/icons/hicolor/scalable/apps"

cp nfc_studio.py "$PKG/usr/bin/nfc-studio"
chmod 755 "$PKG/usr/bin/nfc-studio"
cp nfc-studio.svg "$PKG/usr/share/icons/hicolor/scalable/apps/nfc-studio.svg"
chmod 644 "$PKG/usr/share/icons/hicolor/scalable/apps/nfc-studio.svg"

cat << 'DESKTOP' > "$PKG/usr/share/applications/nfc-studio.desktop"
[Desktop Entry]
Version=1.0
Type=Application
Name=NFC Studio
Comment=Read, write, format, and backup NFC cards and stickers
Exec=/usr/bin/python3 /usr/bin/nfc-studio
Icon=nfc-studio
Terminal=false
Categories=Utility;
StartupNotify=false
DESKTOP

cat << CONTROL > "$PKG/DEBIAN/control"
Package: nfc-studio
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyqt5, python3-pyscard, python3-qrcode, pcscd, libccid
Recommends: libacsccid1
Maintainer: SocialSparky <https://github.com/SocialSparky>
Description: Simple Linux GUI for reading, writing, formatting, and backing up NFC tags
 NFC Studio is a lightweight PyQt5 desktop utility for PC/SC NFC readers.
 Supports NTAG213/215/216 stickers and MIFARE Classic 1K cards, verified
 multi-format NDEF writing, batch writing, formatting, cloning, and bulk
 collection backups to CSV and raw .bin dumps.
CONTROL

cat << 'POSTINST' > "$PKG/DEBIAN/postinst"
#!/usr/bin/env bash
set -e
if command -v systemctl >/dev/null 2>&1; then
    systemctl enable --now pcscd.socket >/dev/null 2>&1 || true
fi
update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
POSTINST
chmod 755 "$PKG/DEBIAN/postinst"

dpkg-deb --build "$PKG"
rm -rf "$PKG"
echo "Built ${PKG}.deb successfully."
