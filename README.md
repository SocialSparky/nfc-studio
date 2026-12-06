# NFC Studio

A simple, self-contained Linux desktop GUI for reading, writing, formatting, cloning, and bulk-backing up NFC stickers and cards using any PC/SC USB reader (tested with the **ACS ACR122U** on Linux Mint 22.3).

## Features
* **Auto-Read on Tap:** Automatically reads NTAG213/215/216 stickers and MIFARE Classic 1K cards when placed on the reader.
* **Clickable Links:** Decoded NDEF URLs and raw ASCII links open directly in your browser.
* **Multi-Format NDEF Writer:** Write URLs, Plain Text, Wi-Fi credentials, Phone Numbers, Emails, SMS, and vCard Contacts.
* **Format & Clone:** Safely wipe/initialize NDEF tags, save raw `.bin` dumps, and clone dumps onto blank tags.
* **Bulk Collection Backup:** Auto-save a stack of cards (e.g., Yoto collections) to `.bin` files with a master `collection.csv` catalog.
* **Zero Background Bloat:** Uses systemd's `pcscd.socket` activation so `pcscd` starts on demand and auto-exits 60 seconds after closing the app.

## Installation

### Option 1: Debian / Ubuntu / Linux Mint (`.deb` Package)
Download the latest `.deb` from the **Releases** page (or build it locally with `./build-deb.sh`) and install:
```bash
sudo apt install ./nfc-studio_1.0.0_all.deb
```

### Option 2: Other Linux Distros (Fedora, Arch, etc.)
1. Install the system prerequisites:
   * **Debian/Ubuntu/Mint:** `sudo apt install python3-pyqt5 python3-pyscard pcscd libccid libacsccid1`
   * **Fedora:** `sudo dnf install python3-qt5 python3-pyscard pcsc-lite pcsc-lite-ccid`
   * **Arch:** `sudo pacman -S python-pyqt5 python-pyscard pcsclite ccid`
2. Enable on-demand `pcscd`:
   ```bash
   sudo systemctl enable --now pcscd.socket
   ```
3. Run the installer:
   ```bash
   ./install.sh
   ```

## Troubleshooting (ACS ACR122U Readers)
If your ACR122U shows up in `lsusb` but doesn't respond in NFC Studio, Linux's built-in `pn533` kernel driver or USB autosuspend may be interfering. Run the included fix script once:
```bash
./acr122u-fix.sh
```
