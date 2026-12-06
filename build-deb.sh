#!/usr/bin/env bash
set -e

VERSION="1.0.0"
PKG="nfc-studio_${VERSION}_all"

rm -rf "$PKG" "${PKG}.deb"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/bin" "$PKG/usr/share/applications"

cp nfc_studio.py "$PKG/usr/bin/nfc-studio"
chmod 755 "$PKG/usr/bin/nfc-studio"

cat << 'DESKTOP' > "$PKG/usr/share/applications/nfc-studio.desktop"
[Desktop Entry]
Version=1.0
Type=Application
Name=NFC Studio
Comment=Read, write, format, and backup NFC cards and stickers
Exec=/usr/bin/python3 /usr/bin/nfc-studio
Icon=media-flash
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
Depends: python3, python3-pyqt5, python3-pyscard, pcscd, libccid
Recommends: libacsccid1
Maintainer: SocialSparky <https://github.com/SocialSparky>
Description: Simple Linux GUI for reading, writing, formatting, and backing up NFC tags
 NFC Studio is a lightweight PyQt5 desktop utility for PC/SC NFC readers.
 Supports NTAG213/215/216 stickers and MIFARE Classic 1K cards, multi-format
 NDEF writing (URL, Text, Wi-Fi, Phone, Email, SMS, vCard), formatting,
 cloning, and bulk collection backups to CSV and raw .bin dumps.
CONTROL

cat << 'POSTINST' > "$PKG/DEBIAN/postinst"
#!/usr/bin/env bash
set -e
if command -v systemctl >/dev/null 2>&1; then
    systemctl enable --now pcscd.socket >/dev/null 2>&1 || true
fi
update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
POSTINST
chmod 755 "$PKG/DEBIAN/postinst"

dpkg-deb --build "$PKG"
rm -rf "$PKG"
echo "Built ${PKG}.deb successfully."
